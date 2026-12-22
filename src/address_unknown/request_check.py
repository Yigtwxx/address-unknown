"""Check where address labels sit in an outgoing order, before they are filled in.

The middleware runs before OpenShell resolves credentials, so it sees labels
as placeholders such as `openshell:resolve:env:v123_AU_TO_CITY`. OpenShell
0.1.12 also resolves a second form, `<prefix>OPENSHELL-RESOLVE-ENV-<key>`,
anywhere in a JSON body (`openshell-core/src/secrets.rs`). An order is refused
when:

- the second form appears anywhere, in any case or percent-encoded;
- a label appears outside the recipient and sender blocks, for example in the
  card text or in a key;
- a recipient field holds plain text, a label of the wrong field, or labels of
  more than one person, or a field of that person is missing;
- the sender block is missing, or holds anything but the owner's labels, or
  misses one;
- the order has a top-level field the service's configuration does not list;
- card text refers to a remote resource, also once the order's own template
  values are filled in: a print service or viewer that fetches it could send a
  merged address field (`{{to.addressLine1}}`) to another host;
- card text holds a script, an event handler, a nested document or a page
  refresh, which can build such a URL where a text search does not see it, or a
  template form other than `{{name}}`, which the guard cannot fill in;
- the body is empty (the middleware lets bodyless reads through itself);
- a placeholder is hidden from a plain JSON reading (escaped, duplicated keys);
- a label appears in the request path or query, in plain or percent-encoded form;
- the body cannot be read in full.
"""

from __future__ import annotations

import html
import json
import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from urllib.parse import unquote_plus

from address_unknown.reply_filter import ConfigError

MARKER = "openshell:resolve:"
# OpenShell's provider alias marker, compared on lower-cased text.
ALIAS_MARKER = "openshell-resolve-env-"
PLACEHOLDER = re.compile(r"openshell:resolve:env:(?:v[0-9]+_)?([A-Za-z_][A-Za-z0-9_]*)")
PLACEHOLDER_ANY_CASE = re.compile(PLACEHOLDER.pattern, re.IGNORECASE)
# Absolute or protocol-relative URLs (also with backslashes), CSS url() and
# @import, and CSS escapes of / and \. Checked after HTML entities are decoded.
REMOTE = re.compile(
    r"[\\/]{2}|url\s*\(|@import|\\0*(?:2f|5c)"
    # A network scheme also works without slashes: browsers read
    # `https:host/path` against a base of another scheme as a remote URL.
    r"|(?<![a-z0-9+.-])(?:https?|ftps?|wss?)\s*:",
    re.IGNORECASE,
)
# What can build or load a remote URL without the card text holding one: scripts,
# event handlers, nested documents (their text is decoded a second time) and
# elements that load another resource or change where URLs point.
ACTIVE = re.compile(
    r"<(?:[\w-]+:)?(?:script|iframe|frame|object|embed|applet|link|base|portal|fencedframe)\b"
    r"|[\s\"'/]on[a-z]+\s*="
    r"|\bsrcdoc\s*="
    r"|\bhttp-equiv\s*=\s*[\"']?\s*refresh"
    r"|\bjava\s*script\s*:",
    re.IGNORECASE,
)
# A CSS escape: up to six hex digits and one space, a line break (which
# disappears), or any other character (which stands for itself).
CSS_ESCAPE = re.compile(
    r"\\(?:([0-9a-f]{1,6})(?:\r\n|[ \t\r\n\f])?|(\r\n|[\r\n\f])|(.))",
    re.IGNORECASE | re.DOTALL,
)
# Browsers take tab, line feed and carriage return out of a URL anywhere in it,
# so `/<tab>/host` is `//host`. They are removed before the remote check.
URL_IGNORED = re.compile(r"[\t\n\r]")
# A namespace name is an identifier, never fetched. These exact declarations
# are taken out before the remote check, so a standard inline SVG passes; any
# other URI, or one that differs by a character, is still refused.
NAMESPACE_DECLARATION = re.compile(
    r"(?<![\w:.-])(?i:xmlns(?::xlink)?)\s*=\s*([\"'])"
    r"http://www\.w3\.org/(?:2000/svg|1999/xlink|1999/xhtml)\1"
)
TEMPLATE = re.compile(r"\{\{\s*([^{}]*?)\s*\}\}")
# The only template form the guard fills in and so can check: `{{name}}`.
PLAIN_NAME = re.compile(r"(?<!\{)\{\{\s*[\w.-]+\s*\}\}(?!\})")
TEMPLATE_ROUNDS = 4
TEMPLATE_MAX_CHARS = 1 << 20
JSON_TYPES: frozenset[str] = frozenset({"application/json"})

Path = tuple[str, ...]


@dataclass(frozen=True)
class RequestConfig:
    """Which labels belong to whom, and where they may appear."""

    people: Mapping[str, Mapping[str, str]]
    sender: Mapping[str, str]
    recipient_block: str = "to"
    sender_block: str = "from"
    fixed_fields: Mapping[str, frozenset[str]] | None = None
    # Top-level fields an order may have besides the two blocks.
    fields: frozenset[str] = frozenset()
    # The top-level object whose values fill `{{name}}` in the order's text.
    template_values: str | None = None
    # Order fields that hold an object; every other one holds a string.
    object_fields: frozenset[str] = frozenset()

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object]) -> RequestConfig:
        people_raw = raw.get("people")
        if not isinstance(people_raw, Mapping) or not people_raw:
            raise ConfigError("people must map each person to field labels")
        people = {
            str(name): _field_map(fields, f"people.{name}")
            for name, fields in people_raw.items()
        }
        sender = _field_map(raw.get("sender"), "sender")
        owners: dict[str, str] = {}
        for owner, fields in [*people.items(), ("sender", sender)]:
            for label in fields.values():
                if label in owners:
                    raise ConfigError(f"label {label} belongs to more than one entry")
                owners[label] = owner
        fixed = _fixed_fields(raw.get("fixed_fields", {}))
        blocks = [raw.get("recipient_block", "to"), raw.get("sender_block", "from")]
        if not all(isinstance(b, str) and b for b in blocks) or blocks[0] == blocks[1]:
            raise ConfigError("recipient_block and sender_block must be distinct names")
        fields = raw.get("request_fields")
        if not isinstance(fields, list) or not all(
            isinstance(f, str) and f and f not in blocks for f in fields
        ):
            raise ConfigError("request_fields must list the order's other fields")
        objects = raw.get("object_fields", [])
        if not isinstance(objects, list) or not set(objects) <= set(fields):
            raise ConfigError("object_fields must list some of request_fields")
        template = raw.get("template_values")
        if template is not None and (
            not isinstance(template, str) or template not in objects
        ):
            raise ConfigError("template_values must name one of object_fields")
        return cls(
            people,
            sender,
            str(blocks[0]),
            str(blocks[1]),
            fixed,
            frozenset(fields),
            template,
            frozenset(objects),
        )


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason_code: str
    labels: int = 0
    # For a label outside the address blocks: who the order was for, which
    # label, whose it is and the top-level field it sat in. These are names from
    # the configuration, never text from the body, so the journal may keep them.
    # An allowed order names its recipient too, for the guard's ledger.
    recipient: str = ""
    label: str = ""
    label_of: str = ""
    field: str = ""


def check_request(
    body: bytes, content_type: str | None, config: RequestConfig
) -> Decision:
    """Allow the order only if every label sits where it belongs."""
    if not body:
        return _deny("body_missing")
    try:
        text = body.decode("utf-8")
    except UnicodeDecodeError:
        return _deny("body_not_utf8")
    # Other types are refused outright: OpenShell also resolves percent-encoded
    # placeholders in form bodies, which a plain text search would miss.
    if _media_type(content_type) not in JSON_TYPES:
        return _deny("body_not_json")
    lower = text.lower()
    if _has_alias(lower):
        return _deny("label_alias")
    try:
        data = json.loads(text, object_pairs_hook=_no_duplicates)
        strings = list(_strings(data, ()))
    except RecursionError:
        return _deny("body_unexpected_shape")
    except (ValueError, _DuplicateKeyError):
        return _deny("body_not_json")
    if not isinstance(data, dict):
        return _deny("body_unexpected_shape")

    # Escaped markers are not resolved by OpenShell, but they are refused anyway.
    if any(_has_alias(s.lower()) for _, s, _ in strings):
        return _deny("label_alias")
    found = sum(s.lower().count(MARKER) for _, s, _ in strings)
    if found != lower.count(MARKER):
        return _deny("label_hidden")

    blocks = {config.recipient_block, config.sender_block}
    values = _template_values(data, config.template_values)
    for path, value, is_key in strings:
        in_block = not is_key and len(path) == 2 and path[0] in blocks
        if in_block:
            continue
        if MARKER in value.lower():
            return _outside(data, value, path, config)
        if is_key:
            continue
        if config.template_values is None and TEMPLATE.search(value):
            return _deny("template_unresolved")
        stages = _fill_stages(value, values)
        if stages is None:
            return _deny("template_unresolved")
        # Every stage, the text as sent included: a service may fill the
        # template once, repeatedly, or not at all.
        for stage in stages:
            lower = stage.lower()
            if MARKER in lower:
                return _outside(data, stage, path, config)
            if _has_alias(lower):
                return _deny("label_alias")
            denied = _loads_something(stage)
            if denied:
                return denied

    if set(data) - blocks - config.fields:
        return _deny("field_unknown")
    for name in config.fields & set(data):
        wanted = dict if name in config.object_fields else str
        if not isinstance(data[name], wanted):
            return _deny("field_unexpected_shape")

    recipient = data.get(config.recipient_block)
    if not isinstance(recipient, dict) or not recipient:
        return _deny("recipient_missing")
    denied, people = _check_recipient(recipient, config)
    if denied:
        return denied
    if len(people) != 1:
        return _deny("recipient_mixed_people" if people else "recipient_not_labelled")
    (person,) = people
    if set(config.people[person]) - set(recipient):
        return _deny("recipient_incomplete")

    sender = data.get(config.sender_block)
    if sender is None:
        return _deny("sender_missing")
    if not isinstance(sender, dict):
        return _deny("sender_unexpected_shape")
    denied = _check_sender(sender, config)
    if denied:
        return denied
    if set(config.sender) - set(sender):
        return _deny("sender_incomplete")
    return Decision(True, "request_allowed", found, recipient=person)


def check_target(path: str, query: str) -> Decision | None:
    """Refuse a label in the request path or query.

    OpenShell does not fill labels in there, so a marker in the URL can only be
    an attempt to move one out of the address blocks.
    """
    for part in (path, query):
        text = part
        for _ in range(4):
            lower = text.lower()
            if MARKER in lower or ALIAS_MARKER in lower:
                return _deny("label_in_url")
            decoded = unquote_plus(text)
            if decoded == text:
                break
            text = decoded
        else:
            return _deny("label_in_url")
    return None


def _has_alias(lower: str) -> bool:
    """The alias marker in lower-cased text, also percent-encoded."""
    text = lower
    for _ in range(4):
        if ALIAS_MARKER in text:
            return True
        decoded = unquote_plus(text).lower()
        if decoded == text:
            return False
        text = decoded
    return True


def _check_recipient(
    block: dict[str, object], config: RequestConfig
) -> tuple[Decision | None, set[str]]:
    people: set[str] = set()
    for field, value in block.items():
        if not isinstance(value, str):
            return _deny("address_field_unexpected"), people
        label = _sole_label(value)
        if label is None:
            if MARKER in value.lower():
                return _deny("label_mixed_with_text"), people
            denied = _plain_value(field, value, config)
            if denied:
                return denied, people
            continue
        owner = next(
            (p for p, f in config.people.items() if f.get(field) == label), None
        )
        if owner is None:
            return _deny(_misplaced(label, config, sender_side=False)), people
        people.add(owner)
    return None, people


def _check_sender(block: dict[str, object], config: RequestConfig) -> Decision | None:
    for field, value in block.items():
        if not isinstance(value, str):
            return _deny("address_field_unexpected")
        label = _sole_label(value)
        if label is None:
            if MARKER in value.lower():
                return _deny("label_mixed_with_text")
            denied = _plain_value(field, value, config)
            if denied:
                return denied
            continue
        if config.sender.get(field) != label:
            return _deny(_misplaced(label, config, sender_side=True))
    return None


def _misplaced(label: str, config: RequestConfig, *, sender_side: bool) -> str:
    if label in config.sender.values():
        return "label_wrong_field" if sender_side else "recipient_is_sender"
    if any(label in fields.values() for fields in config.people.values()):
        return "sender_not_owner" if sender_side else "label_wrong_field"
    return "label_unknown"


def _plain_value(field: str, value: str, config: RequestConfig) -> Decision | None:
    allowed = (config.fixed_fields or {}).get(field)
    if allowed is not None:
        return None if value in allowed else _deny("address_fixed_value")
    labelled = {f for fields in config.people.values() for f in fields}
    if field in labelled or field in config.sender:
        return _deny("address_plain_text")
    return _deny("address_field_unknown")


def _sole_label(value: str) -> str | None:
    match = PLACEHOLDER.fullmatch(value)
    return match.group(1) if match else None


def _template_values(data: dict[str, object], key: str | None) -> dict[str, str]:
    """`{{name}}` to its value, from the order's own template object."""
    if key is None:
        return {}
    values: dict[str, str] = {}

    def walk(node: object, prefix: str) -> None:
        if isinstance(node, dict):
            for name, value in node.items():
                walk(value, f"{prefix}{name}.")
        elif isinstance(node, list):
            for index, item in enumerate(node):
                walk(item, f"{prefix}{index}.")
        elif node is not None:
            values[prefix[:-1]] = str(node)

    walk(data.get(key), "")
    return values


def _fill_stages(text: str, values: Mapping[str, str]) -> list[str] | None:
    """The text as sent and after each round of filling `{{name}}` from these
    values, or None when the values keep filling each other in or the text
    would grow past TEMPLATE_MAX_CHARS."""
    stages = [text]
    for _ in range(TEMPLATE_ROUNDS):
        filled = _fill_once(stages[-1], values)
        if filled is None:
            return None
        if filled == stages[-1]:
            return stages
        stages.append(filled)
    return None


def _fill_once(text: str, values: Mapping[str, str]) -> str | None:
    """One round of filling, refused before the result outgrows the limit."""
    parts: list[str] = []
    size = 0
    end = 0
    for match in TEMPLATE.finditer(text):
        piece = values.get(match.group(1), match.group(0))
        size += match.start() - end + len(piece)
        if size > TEMPLATE_MAX_CHARS:
            return None
        parts += [text[end : match.start()], piece]
        end = match.end()
    if size + len(text) - end > TEMPLATE_MAX_CHARS:
        return None
    parts.append(text[end:])
    return "".join(parts)


def _strings(node: object, path: Path) -> Iterator[tuple[Path, str, bool]]:
    """Every key and string value with its path, and whether it is a key."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield (*path, key), key, True
            yield from _strings(value, (*path, key))
    elif isinstance(node, list):
        for index, item in enumerate(node):
            yield from _strings(item, (*path, str(index)))
    elif isinstance(node, str):
        yield path, node, False


class _DuplicateKeyError(Exception):
    pass


def _no_duplicates(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise _DuplicateKeyError
        result[key] = value
    return result


def _loads_something(stage: str) -> Decision | None:
    """Refuse card text that could make whatever opens the card fetch a URL.

    Read as sent and with the names nothing filled taken out, since a service
    may print an unknown or empty one as nothing (`/{{nope}}/host`)."""
    for text in dict.fromkeys((stage, TEMPLATE.sub("", stage))):
        markup = html.unescape(text)
        if ACTIVE.search(markup):
            return _deny("active_content")
        for urls in dict.fromkeys((markup, CSS_ESCAPE.sub(_css_char, markup))):
            if REMOTE.search(_remote_text(urls)):
                return _deny("remote_reference")
    # A comment, a block or `{{{name}}}`: a service may print it as anything.
    if "{{" in PLAIN_NAME.sub("", stage):
        return _deny("template_unresolved")
    return None


def _css_char(match: re.Match[str]) -> str:
    digits, line_break, char = match.groups()
    if digits:
        code = int(digits, 16)
        return chr(code) if code <= 0x10FFFF else "\ufffd"
    return "" if line_break else char


def _remote_text(text: str) -> str:
    """Decoded card text as a browser reads its URLs: tab and line breaks gone,
    the allowed namespace declarations taken out."""
    # A space, so taking one out cannot join two slashes around it.
    return NAMESPACE_DECLARATION.sub(" ", URL_IGNORED.sub("", text))


def _deny(reason_code: str) -> Decision:
    return Decision(False, reason_code)


def _outside(
    data: dict[str, object], text: str, path: Path, config: RequestConfig
) -> Decision:
    """Refuse a label outside the address blocks, named from the configuration."""
    found = PLACEHOLDER_ANY_CASE.search(text)
    owner = _label_owner(found.group(1) if found else "", config)
    known = {config.recipient_block, config.sender_block} | config.fields
    return Decision(
        False,
        "label_outside_address",
        recipient=_recipient_person(data, config),
        label=found.group(1) if found and owner != "unknown" else "unknown",
        label_of=owner,
        field=path[0] if path and path[0] in known else "other",
    )


def _label_owner(label: str, config: RequestConfig) -> str:
    if not label:
        return "unknown"
    if label in config.sender.values():
        return "owner"
    return next(
        (p for p, fields in config.people.items() if label in fields.values()),
        "unknown",
    )


def _recipient_person(data: dict[str, object], config: RequestConfig) -> str:
    """The one person whose labels fill the recipient block, if there is one."""
    block = data.get(config.recipient_block)
    if not isinstance(block, dict):
        return "unknown"
    people: set[str] = set()
    for field, value in block.items():
        label = _sole_label(value) if isinstance(value, str) else None
        if label is None:
            continue
        people.update(
            p for p, fields in config.people.items() if fields.get(field) == label
        )
    return people.pop() if len(people) == 1 else "unknown"


def _media_type(content_type: str | None) -> str:
    if not content_type:
        return ""
    return content_type.split(";", 1)[0].strip().lower()


def _field_map(raw: object, name: str) -> dict[str, str]:
    if not isinstance(raw, Mapping) or not raw:
        raise ConfigError(f"{name} must map fields to labels")
    result: dict[str, str] = {}
    for field, label in raw.items():
        if not isinstance(label, str) or not re.fullmatch(
            r"[A-Za-z_][A-Za-z0-9_]*", label
        ):
            raise ConfigError(f"{name}.{field} must be a label name")
        result[str(field)] = label
    return result


def _fixed_fields(raw: object) -> dict[str, frozenset[str]]:
    if not isinstance(raw, Mapping):
        raise ConfigError("fixed_fields must map fields to allowed values")
    result: dict[str, frozenset[str]] = {}
    for field, values in raw.items():
        if not isinstance(values, list) or not all(isinstance(v, str) for v in values):
            raise ConfigError(f"fixed_fields.{field} must be a list of strings")
        result[str(field)] = frozenset(values)
    return result
