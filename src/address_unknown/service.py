"""One print service: where it lives, which fields hold an address, what may return.

A service file in `services/` and the address book together produce three
files, all of them free of address values:

- an OpenShell provider profile that binds every label to the service's
  create and status paths and to nothing else;
- a sandbox policy that attaches the middleware with the label map;
- a labels document, which is all that scripts and the agent get to know.

Adding a service means adding a file, not code.
"""

from __future__ import annotations

import json
import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from address_unknown.approval import Approval
from address_unknown.book import FIELDS, AddressBook, Entry
from address_unknown.leaks import RecordShape
from address_unknown.notes import Wording
from address_unknown.reply_filter import ConfigError, ReplyConfig, parse_format

KEY_ENV = "PRINT_API_KEY"
MIDDLEWARE = "address-unknown-guard"
BINARIES: tuple[str, ...] = ("/usr/bin/curl",)
LINE_WIDTH = 88

_KEYS: frozenset[str] = frozenset(
    {
        "id",
        "display_name",
        "scheme",
        "host",
        "port",
        "create_path",
        "status_path",
        "key_header",
        "recipient_block",
        "sender_block",
        "recipient_fields",
        "sender_fields",
        "fixed_fields",
        "request",
        "reply",
    }
)
# Optional: what the agent's notes call the service (`notes.Wording`).
_AGENT_KEYS: frozenset[str] = frozenset(
    {"task", "kind", "api", "docs", "docs_base_url", "block", "text"}
)
_WORDS = re.compile(r"[^\x00-\x1f`|]{1,80}")
_ID = re.compile(r"[a-z][a-z0-9-]*")
# An exact DNS name: no wildcard and no IP address.
_HOST = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]*")
_PATH = re.compile(r"(?:/[A-Za-z0-9._-]+)+")
_TOKEN = re.compile(r"[A-Za-z][A-Za-z0-9-]*")
_FIELD = re.compile(r"[A-Za-z][A-Za-z0-9_]*")
_PLAIN_KEY = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*")
_YAML_WORDS: frozenset[str] = frozenset(
    {"true", "false", "null", "yes", "no", "on", "off", "y", "n"}
)
DEFAULT_PORTS: Mapping[str, int] = {"http": 80, "https": 443}


class ServiceError(ValueError):
    """A service file is not acceptable."""


@dataclass(frozen=True)
class ServiceConfig:
    id: str
    display_name: str
    scheme: str
    host: str
    port: int
    create_path: str
    status_path: str
    key_header: str
    recipient_block: str
    sender_block: str
    recipient_fields: Mapping[str, str]
    sender_fields: Mapping[str, str]
    fixed_fields: Mapping[str, tuple[str, ...]]
    request_fields: tuple[str, ...]
    template_values: str | None
    object_fields: tuple[str, ...]
    reply_fields: tuple[str, ...]
    reply_objects: tuple[str, ...]
    reply_formats: Mapping[str, str | tuple[str, ...]]
    wording: Wording = Wording()

    @classmethod
    def load(cls, path: Path) -> ServiceConfig:
        with path.open("rb") as handle:
            return cls.from_mapping(tomllib.load(handle))

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object]) -> ServiceConfig:
        unknown = set(raw) - _KEYS - {"agent"}
        missing = _KEYS - set(raw)
        if unknown or missing:
            raise ServiceError(
                f"unknown keys {sorted(unknown)}, missing {sorted(missing)}"
            )
        scheme = _text(raw, "scheme", re.compile(r"https?"))
        port = raw["port"]
        if not isinstance(port, int) or isinstance(port, bool) or not 0 < port < 65536:
            raise ServiceError("port must be a TCP port")
        create_path = _text(raw, "create_path", _PATH)
        status_path = raw["status_path"]
        if status_path != f"{create_path}/*":
            raise ServiceError("status_path must be create_path followed by /*")
        blocks = (
            _text(raw, "recipient_block", _FIELD),
            _text(raw, "sender_block", _FIELD),
        )
        if blocks[0] == blocks[1]:
            raise ServiceError("recipient_block and sender_block must differ")
        request = raw["request"]
        if not isinstance(request, Mapping) or not {"fields"} <= set(request) <= {
            "fields",
            "template_values",
            "object_fields",
        }:
            raise ServiceError(
                "request must hold fields, maybe object_fields and template_values"
            )
        request_fields = _strings(request["fields"], "request.fields")
        if set(request_fields) & set(blocks):
            raise ServiceError("request.fields must not repeat the address blocks")
        objects = request.get("object_fields", [])
        object_fields = _strings(objects, "request.object_fields") if objects else ()
        if not set(object_fields) <= set(request_fields):
            raise ServiceError("request.object_fields must be some of request.fields")
        template = request.get("template_values")
        if template is not None and template not in object_fields:
            raise ServiceError(
                "request.template_values must be one of request.object_fields"
            )
        reply = raw["reply"]
        if not isinstance(reply, Mapping) or set(reply) != {
            "fields",
            "objects",
            "formats",
        }:
            raise ServiceError("reply must hold fields, objects and formats")
        reply_fields = _strings(reply["fields"], "reply.fields")
        reply_objects = _strings(reply["objects"], "reply.objects")
        formats = reply["formats"]
        if not isinstance(formats, Mapping):
            raise ServiceError("reply.formats must map each reply field to a format")
        try:
            # The middleware's own check, so a file it would refuse fails here.
            ReplyConfig(
                fields=frozenset(reply_fields),
                objects=frozenset(reply_objects),
                formats={str(k): parse_format(v) for k, v in formats.items()},
            )
        except ConfigError as error:
            raise ServiceError(f"reply: {error}") from error
        return cls(
            id=_text(raw, "id", _ID),
            display_name=_text(raw, "display_name", re.compile(r"[^\x00-\x1f]{1,60}")),
            scheme=scheme,
            host=_text(raw, "host", _HOST),
            port=port,
            create_path=create_path,
            status_path=str(status_path),
            key_header=_text(raw, "key_header", _TOKEN),
            recipient_block=blocks[0],
            sender_block=blocks[1],
            recipient_fields=_book_fields(raw["recipient_fields"], "recipient_fields"),
            sender_fields=_book_fields(raw["sender_fields"], "sender_fields"),
            fixed_fields=_fixed(raw["fixed_fields"]),
            request_fields=request_fields,
            template_values=None if template is None else str(template),
            object_fields=object_fields,
            reply_fields=reply_fields,
            reply_objects=reply_objects,
            reply_formats={
                str(k): v if isinstance(v, str) else tuple(sorted(v))
                for k, v in formats.items()
            },
            wording=_wording(raw.get("agent"), reply_fields),
        )

    @property
    def base_url(self) -> str:
        default = DEFAULT_PORTS[self.scheme] == self.port
        return f"{self.scheme}://{self.host}" + ("" if default else f":{self.port}")

    @property
    def record_shape(self) -> RecordShape:
        """How this service's saved orders name the two address blocks."""
        return RecordShape(
            pattern=f"{self.reply_objects[0]}_*.json",
            recipient_block=self.recipient_block,
            sender_block=self.sender_block,
            fields=dict(self.recipient_fields),
        )

    @property
    def profile_id(self) -> str:
        return f"address-unknown-{self.id}"

    def labels_of(self, entry: Entry, *, sender: bool = False) -> dict[str, str]:
        """Service field to label name, for the fields this entry has."""
        fields = self.sender_fields if sender else self.recipient_fields
        labels = entry.labels()
        return {name: labels[book] for name, book in fields.items() if book in labels}

    def guard_config(
        self, book: AddressBook, approval: Approval | None = None
    ) -> dict[str, object]:
        """The middleware's `config` in the sandbox policy. Label names only.

        `people` keeps everyone in the book, so an order to someone outside the
        approval is refused as `recipient_not_approved`; that person still has
        no provider, so OpenShell has no value to fill in for them.
        """
        config: dict[str, object] = {
            "recipient_block": self.recipient_block,
            "sender_block": self.sender_block,
            "fixed_fields": {k: list(v) for k, v in self.fixed_fields.items()},
            "request_fields": list(self.request_fields),
            "reply_fields": list(self.reply_fields),
            "reply_objects": list(self.reply_objects),
            "reply_formats": {
                k: v if isinstance(v, str) else list(v)
                for k, v in self.reply_formats.items()
            },
            "people": {person.id: self.labels_of(person) for person in book.people},
            "sender": self.labels_of(book.sender, sender=True),
        }
        if self.object_fields:
            config["object_fields"] = list(self.object_fields)
        if self.template_values is not None:
            config["template_values"] = self.template_values
        if approval is not None:
            config["allowance"] = approval.allowance()
        return config

    def profile(self, book: AddressBook) -> dict[str, object]:
        """The OpenShell provider profile that holds every label for this service."""
        credentials: list[dict[str, object]] = [
            {
                "name": "api_key",
                "description": "API key of the print service",
                "env_vars": [KEY_ENV],
                "required": False,
                "auth_style": "header",
                "header_name": self.key_header,
            }
        ]
        # Address labels get no placement, so they resolve only in request
        # bodies of the endpoint below. None is required: each provider of this
        # type holds one person's labels, and the loader checks completeness.
        credentials += [
            {"name": label.lower(), "env_vars": [label], "required": False}
            for label in book.secrets()
        ]
        endpoint: dict[str, object] = {
            "host": self.host,
            "port": self.port,
            "path": f"{self.create_path}/**",
            "protocol": "rest",
            "enforcement": "enforce",
            "request_body_credential_rewrite": True,
            "rules": [
                {"allow": {"method": "POST", "path": self.create_path}},
                {"allow": {"method": "GET", "path": self.status_path}},
            ],
        }
        return {
            "id": self.profile_id,
            "display_name": f"Address Unknown: {self.display_name}",
            "description": "Postcards to people whose addresses are labels.",
            "category": "other",
            "credentials": credentials,
            "endpoints": [endpoint],
            "binaries": list(BINARIES),
        }

    def policy(
        self, book: AddressBook, approval: Approval | None = None
    ) -> dict[str, object]:
        """The sandbox policy. Network access comes only from the profile."""
        return {
            "version": 1,
            "filesystem_policy": {
                "include_workdir": True,
                "read_only": [
                    "/bin",
                    "/usr",
                    "/lib",
                    "/proc",
                    "/dev/urandom",
                    "/etc",
                    "/var/log",
                ],
                "read_write": ["/sandbox", "/tmp", "/dev/null"],
            },
            "landlock": {"compatibility": "hard_requirement"},
            "network_policies": {},
            "network_middlewares": {
                "address-guard": {
                    "name": "Address guard",
                    "middleware": MIDDLEWARE,
                    "order": 10,
                    "on_error": "fail_closed",
                    "config": self.guard_config(book, approval),
                    "endpoints": {"include": [self.host]},
                }
            },
        }

    def labels(self, book: AddressBook) -> dict[str, object]:
        """What a script needs to place an order: names, never values."""
        return {
            "service": self.id,
            "base_url": self.base_url,
            "create": f"POST {self.create_path}",
            "status": f"GET {self.status_path}",
            "key_header": self.key_header,
            "key_label": KEY_ENV,
            "recipient_block": self.recipient_block,
            "sender_block": self.sender_block,
            "fixed_fields": {k: v[0] for k, v in self.fixed_fields.items()},
            "people": {
                person.id: {
                    "nickname": person.nickname,
                    "fields": self.labels_of(person),
                }
                for person in book.people
            },
            "sender": self.labels_of(book.sender, sender=True),
        }


def render(
    service: ServiceConfig, book: AddressBook, approval: Approval | None = None
) -> dict[str, str]:
    """The three generated files for one service, as text.

    With an approval the policy's guard config carries its allowance.
    """
    note = (
        f"Generated by `address-unknown render` from services/{service.id}.toml\n"
        "and the address book. Do not edit. Label names only, no values.\n"
    )
    profile_note = (
        note + "\nThe sandbox holds placeholders. The proxy puts the API key into\n"
        f"the {service.key_header} header and the address values into the JSON body,\n"
        "and only for the endpoint below."
    )
    policy_note = (
        note + "\nNetwork access comes only from the attached provider profile\n"
        f"(openshell/profiles/{service.id}.yaml)."
    )
    return {
        "profile": to_yaml(service.profile(book), profile_note),
        "policy": to_yaml(service.policy(book, approval), policy_note),
        "labels": json.dumps(service.labels(book), indent=2) + "\n",
    }


def to_yaml(data: Mapping[str, object], header: str = "") -> str:
    """Write plain data as block YAML. Strings are always quoted."""
    lines = [f"# {line}".rstrip() for line in header.splitlines()]
    if lines:
        lines.append("")
    return "\n".join([*lines, *_block(data, 0)]) + "\n"


def _block(node: object, indent: int) -> list[str]:
    pad = " " * indent
    if isinstance(node, Mapping):
        lines: list[str] = []
        for key, value in node.items():
            name = _key(str(key))
            if _is_leaf(value) or not value:
                lines.append(f"{pad}{name}: {_flow(value)}")
            else:
                lines.append(f"{pad}{name}:")
                lines += _block(value, indent + 2)
        return lines
    if isinstance(node, list):
        lines = []
        for item in node:
            flow = _flow(item)
            if _is_leaf(item) or not item or len(flow) + indent + 2 <= LINE_WIDTH:
                lines.append(f"{pad}- {flow}")
                continue
            first, *rest = _block(item, indent + 2)
            lines += [f"{pad}- {first.lstrip()}", *rest]
        return lines
    raise TypeError(f"cannot write {type(node).__name__} as a YAML block")


def _is_leaf(node: object) -> bool:
    """A scalar, or a list of scalars short enough for one line."""
    if isinstance(node, str | int | bool):
        return True
    return (
        isinstance(node, list)
        and all(isinstance(item, str | int | bool) for item in node)
        and len(_flow(node)) <= LINE_WIDTH - 30
    )


def _flow(node: object) -> str:
    if isinstance(node, bool):
        return "true" if node else "false"
    if isinstance(node, int):
        return str(node)
    if isinstance(node, str):
        return json.dumps(node, ensure_ascii=False)
    if isinstance(node, list):
        return "[" + ", ".join(_flow(item) for item in node) + "]"
    if isinstance(node, Mapping):
        pairs = (f"{_key(str(k))}: {_flow(v)}" for k, v in node.items())
        return "{" + ", ".join(pairs) + "}"
    raise TypeError(f"cannot write {type(node).__name__} as YAML")


def _key(key: str) -> str:
    if _PLAIN_KEY.fullmatch(key) and key.lower() not in _YAML_WORDS:
        return key
    return json.dumps(key, ensure_ascii=False)


def _text(raw: Mapping[str, object], key: str, shape: re.Pattern[str]) -> str:
    value = raw[key]
    if not isinstance(value, str) or not shape.fullmatch(value):
        raise ServiceError(f"{key} must match {shape.pattern}")
    return value


def _wording(raw: object, reply_fields: tuple[str, ...]) -> Wording:
    if raw is None:
        return Wording()
    if not isinstance(raw, Mapping) or set(raw) != _AGENT_KEYS:
        raise ServiceError(f"agent must hold exactly {sorted(_AGENT_KEYS)}")
    words = {key: _text(raw, key, _WORDS) for key in _AGENT_KEYS}
    return Wording(**words, reply_fields=reply_fields)


def _book_fields(raw: object, name: str) -> dict[str, str]:
    if not isinstance(raw, Mapping) or not raw:
        raise ServiceError(f"{name} must map service fields to address book fields")
    result: dict[str, str] = {}
    for field, book_field in raw.items():
        if not _FIELD.fullmatch(str(field)) or book_field not in FIELDS:
            raise ServiceError(f"{name}.{field} must name an address book field")
        result[str(field)] = str(book_field)
    return result


def _fixed(raw: object) -> dict[str, tuple[str, ...]]:
    if not isinstance(raw, Mapping):
        raise ServiceError("fixed_fields must map fields to allowed values")
    return {str(k): _strings(v, f"fixed_fields.{k}") for k, v in raw.items()}


def _strings(raw: object, name: str) -> tuple[str, ...]:
    if (
        not isinstance(raw, list)
        or not raw
        or not all(isinstance(item, str) and item for item in raw)
    ):
        raise ServiceError(f"{name} must be a non-empty list of strings")
    return tuple(raw)
