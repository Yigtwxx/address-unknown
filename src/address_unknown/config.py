"""The `config` object of the middleware entry in a sandbox policy.

It holds label names, never their values. Unknown keys are refused.
"""

from __future__ import annotations

import re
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


ALLOWANCE_KEY = "allowance"
_ALLOWANCE_KEYS: frozenset[str] = frozenset({"batch", "per_recipient", "people"})
# The batch names the ledger file, so it is a plain name.
_BATCH = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,63}")


@dataclass(frozen=True)
class Allowance:
    """The owner's approval: who may get a card in this batch, and how many."""

    batch: str
    per_recipient: int
    people: frozenset[str]

    @classmethod
    def from_mapping(cls, raw: object, known: frozenset[str]) -> Allowance:
        if not isinstance(raw, Mapping) or set(raw) != _ALLOWANCE_KEYS:
            raise ConfigError(f"allowance needs exactly {sorted(_ALLOWANCE_KEYS)}")
        batch, limit, people = raw["batch"], raw["per_recipient"], raw["people"]
        # The policy reaches the guard as a protobuf Struct: numbers are floats.
        if isinstance(limit, float) and limit.is_integer():
            limit = int(limit)
        if not isinstance(batch, str) or not _BATCH.fullmatch(batch):
            raise ConfigError("allowance.batch must be a plain name")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ConfigError("allowance.per_recipient must be at least 1")
        if (
            not isinstance(people, list)
            or not people
            or not all(isinstance(p, str) and p in known for p in people)
        ):
            raise ConfigError("allowance.people must list people of the config")
        return cls(batch=batch, per_recipient=limit, people=frozenset(people))


@dataclass(frozen=True)
class GuardConfig:
    reply: ReplyConfig
    request: RequestConfig
    # Optional: without it the guard keeps no ledger, as in every saved run.
    allowance: Allowance | None = None

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object]) -> GuardConfig:
        unknown = set(raw) - REPLY_KEYS - REQUEST_KEYS - {ALLOWANCE_KEY}
        if unknown:
            raise ConfigError(f"unknown config keys: {sorted(unknown)}")
        reply = ReplyConfig.from_mapping(
            {k: v for k, v in raw.items() if k in REPLY_KEYS}
        )
        request = RequestConfig.from_mapping(
            {k: v for k, v in raw.items() if k in REQUEST_KEYS}
        )
        allowance = None
        if ALLOWANCE_KEY in raw:
            allowance = Allowance.from_mapping(
                raw[ALLOWANCE_KEY], frozenset(request.people)
            )
        return cls(reply=reply, request=request, allowance=allowance)
