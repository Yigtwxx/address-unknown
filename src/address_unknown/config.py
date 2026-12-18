"""The `config` object of the middleware entry in a sandbox policy.

It holds label names, never their values. Unknown keys are refused.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from address_unknown.reply_filter import ConfigError, ReplyConfig
from address_unknown.request_check import RequestConfig

REPLY_KEYS: frozenset[str] = frozenset(
    {"reply_fields", "reply_objects", "reply_formats"}
)
REQUEST_KEYS: frozenset[str] = frozenset(
    {
        "people",
        "sender",
        "recipient_block",
        "sender_block",
        "fixed_fields",
        "request_fields",
        "template_values",
        "object_fields",
    }
)


@dataclass(frozen=True)
class GuardConfig:
    reply: ReplyConfig
    request: RequestConfig

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object]) -> GuardConfig:
        unknown = set(raw) - REPLY_KEYS - REQUEST_KEYS
        if unknown:
            raise ConfigError(f"unknown config keys: {sorted(unknown)}")
        reply = ReplyConfig.from_mapping(
            {k: v for k, v in raw.items() if k in REPLY_KEYS}
        )
        request = RequestConfig.from_mapping(
            {k: v for k, v in raw.items() if k in REQUEST_KEYS}
        )
        return cls(reply=reply, request=request)
