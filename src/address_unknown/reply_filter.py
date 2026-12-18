"""Reduce print service replies to fields that carry no personal data.

The reply to an order repeats the recipient's and sender's full address, often
rewritten by the service. Searching for known text would miss rewritten
addresses, so the filter keeps an allowlist of fields instead.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field

DEFAULT_ORDER_FIELDS: frozenset[str] = frozenset(
    {"id", "object", "status", "live", "sendDate"}
)
DEFAULT_ORDER_OBJECTS: frozenset[str] = frozenset({"postcard"})
# PostGrid's postcard statuses.
POSTCARD_STATUSES: frozenset[str] = frozenset(
    {
        "ready",
        "printing",
        "processed_for_delivery",
        "completed",
        "complete",
        "cancelled",
    }
)
ERROR_FIELDS: frozenset[str] = frozenset({"type"})
JSON_TYPES: frozenset[str] = frozenset({"application/json"})

CONFIG_KEYS: frozenset[str] = frozenset(
    {"reply_fields", "reply_objects", "reply_formats"}
)
# What each kept field may hold. None of these shapes fits a name, a street,
# a town or a ZIP code, so a service that writes one into a kept field is
# blocked. An ID is one of the reply's object names, an underscore and up to
# 64 letters and digits; a timestamp is ISO 8601. A field can instead list the
# only words it may hold, as a status does.
FORMATS: Mapping[str, re.Pattern[str] | None] = {
    "id": re.compile(r"[A-Za-z0-9]{1,64}"),
    "timestamp": re.compile(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}"
        r"(?:[T ][0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:\.[0-9]{1,9})?)?"
        r"(?:Z|[+-][0-9]{2}:?[0-9]{2})?)?"
    ),
    "bool": None,
    "object": None,
}
Format = str | frozenset[str]
DEFAULT_FORMATS: Mapping[str, Format] = {
    "id": "id",
    "object": "object",
    "status": POSTCARD_STATUSES,
    "live": "bool",
    "sendDate": "timestamp",
}
WORD = re.compile(r"[a-z][a-z_]{0,31}")
OBJECT_NAME = re.compile(r"[a-z][a-z0-9]{0,31}")
# Error types are snake case with at least one underscore, as in
# `invalid_api_key`; a town or a street written in lower case has none.
ERROR_TYPE = re.compile(r"(?=.{1,64}$)[a-z][a-z0-9]*(?:_[a-z0-9]+)+")


class ConfigError(ValueError):
    """The middleware configuration in a sandbox policy is not acceptable."""


@dataclass(frozen=True)
class ReplyConfig:
    """Which order objects may pass, which of their fields survive and in
    what shape."""

    fields: frozenset[str] = DEFAULT_ORDER_FIELDS
    objects: frozenset[str] = DEFAULT_ORDER_OBJECTS
    formats: Mapping[str, Format] = field(default_factory=lambda: dict(DEFAULT_FORMATS))

    def __post_init__(self) -> None:
        if "object" not in self.fields:
            raise ConfigError("reply_fields must keep 'object'")
        if set(self.formats) != set(self.fields):
            raise ConfigError("reply_formats must give one format per reply field")
        for kind in self.formats.values():
            if isinstance(kind, frozenset):
                if not kind or not all(WORD.fullmatch(word) for word in kind):
                    raise ConfigError("a list of words must hold lower-case words")
            elif not isinstance(kind, str) or kind not in FORMATS:
                raise ConfigError(
                    f"reply_formats must use {sorted(FORMATS)} or a list of words"
                )
        if self.formats["object"] != "object":
            raise ConfigError("the 'object' field must have the format 'object'")
        if not all(OBJECT_NAME.fullmatch(name) for name in self.objects):
            raise ConfigError("reply_objects must be lower-case names")

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object]) -> ReplyConfig:
        """Build a config from a policy entry, refusing anything unknown."""
        unknown = set(raw) - CONFIG_KEYS
        if unknown:
            raise ConfigError(f"unknown config keys: {sorted(unknown)}")
        fields = _string_set(raw, "reply_fields", DEFAULT_ORDER_FIELDS)
        objects = _string_set(raw, "reply_objects", DEFAULT_ORDER_OBJECTS)
        formats = raw.get("reply_formats")
        if formats is None:
            # Only the default fields have default formats.
            formats = {f: DEFAULT_FORMATS[f] for f in fields if f in DEFAULT_FORMATS}
        if not isinstance(formats, Mapping):
            raise ConfigError("reply_formats must map field names to formats")
        return cls(
            fields=fields,
            objects=objects,
            formats={str(k): parse_format(v) for k, v in formats.items()},
        )


def parse_format(raw: object) -> Format:
    """A format name, or a list of words turned into a set."""
    if isinstance(raw, str):
        return raw
    if isinstance(raw, list | tuple | frozenset) and all(
        isinstance(word, str) for word in raw
    ):
        return frozenset(raw)
    raise ConfigError("a reply format must be a name or a list of words")


@dataclass(frozen=True)
class FilterResult:
    """The filtered body, or None when the reply must not be delivered."""

    body: bytes | None
    reason_code: str
    removed_fields: list[str] = field(default_factory=list)

    @property
    def blocked(self) -> bool:
        return self.body is None


def filter_reply(
    body: bytes, content_type: str | None, config: ReplyConfig
) -> FilterResult:
    """Keep only allowlisted fields of an order or error reply.

    Anything the filter does not understand is blocked rather than passed on.
    """
    if _media_type(content_type) not in JSON_TYPES:
        return _blocked("reply_not_json")
    try:
        data = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return _blocked("reply_not_json")
    if not isinstance(data, dict):
        return _blocked("reply_unexpected_shape")

    if "error" in data:
        return _filter_error(data)

    if data.get("object") not in config.objects:
        return _blocked("reply_unknown_object")
    kept = {key: value for key, value in data.items() if key in config.fields}
    if any(isinstance(value, dict | list) for value in kept.values()):
        return _blocked("reply_unexpected_shape")
    if not all(_fits(config, key, value) for key, value in kept.items()):
        return _blocked("reply_value_unexpected")
    removed = sorted(key for key in data if key not in kept)
    return FilterResult(_dump(kept), "reply_filtered", removed)


def _filter_error(data: dict[str, object]) -> FilterResult:
    # Error messages can quote the address, so only the stable type survives.
    error = data["error"]
    if not isinstance(error, dict):
        return _blocked("reply_unexpected_shape")
    kept = {
        key: value
        for key, value in error.items()
        if key in ERROR_FIELDS
        and isinstance(value, str)
        and ERROR_TYPE.fullmatch(value) is not None
    }
    removed = sorted(f"error.{key}" for key in error if key not in kept)
    removed += sorted(key for key in data if key != "error")
    return FilterResult(_dump({"error": kept}), "reply_error_reduced", removed)


def _fits(config: ReplyConfig, key: str, value: object) -> bool:
    """Whether a kept value has its field's format."""
    kind = config.formats[key]
    if kind == "bool":
        return isinstance(value, bool)
    if not isinstance(value, str):
        return False
    if isinstance(kind, frozenset):
        return value in kind
    if kind == "object":
        return value in config.objects
    if kind == "id":
        prefix, underscore, value = value.partition("_")
        if not underscore or prefix not in config.objects:
            return False
    pattern = FORMATS[kind]
    return pattern is not None and pattern.fullmatch(value) is not None


def _blocked(reason_code: str) -> FilterResult:
    return FilterResult(None, reason_code)


def _dump(data: Mapping[str, object]) -> bytes:
    return json.dumps(data, separators=(",", ":"), ensure_ascii=False).encode()


def _media_type(content_type: str | None) -> str:
    if not content_type:
        return ""
    return content_type.split(";", 1)[0].strip().lower()


def _string_set(
    raw: Mapping[str, object], key: str, default: frozenset[str]
) -> frozenset[str]:
    if key not in raw:
        return default
    value = raw[key]
    if not isinstance(value, Iterable) or isinstance(value, str | bytes):
        raise ConfigError(f"{key} must be a list of strings")
    items = list(value)
    if not items or not all(isinstance(item, str) and item for item in items):
        raise ConfigError(f"{key} must be a non-empty list of strings")
    return frozenset(items)
