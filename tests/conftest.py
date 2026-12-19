import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "src" / "address_unknown" / "gen"


def _generate_stubs() -> None:
    """Build the gRPC stubs that scripts/gen_proto.sh builds (Git ignores
    them), so that a fresh clone can run the tests without WSL or setup."""
    from importlib.resources import files

    from grpc_tools import protoc

    GEN.mkdir(parents=True, exist_ok=True)
    # `python -m grpc_tools.protoc` adds the well-known types; main() does not.
    well_known = files("grpc_tools") / "_proto"
    code = protoc.main(
        [
            "protoc",
            f"-I{ROOT / 'proto'}",
            f"-I{well_known}",
            f"--python_out={GEN}",
            f"--grpc_python_out={GEN}",
            "extension.proto",
            "supervisor_middleware.proto",
        ]
    )
    if code != 0:
        raise RuntimeError(f"protoc failed with exit code {code}")
    flat = re.compile(r"^import (extension_pb2|supervisor_middleware_pb2) as", re.M)
    for path in GEN.glob("*.py"):
        text = path.read_text("utf-8")
        path.write_text(flat.sub(r"from . import \1 as", text), "utf-8", newline="\n")
    (GEN / "__init__.py").touch()


if not (GEN / "__init__.py").is_file():
    _generate_stubs()

from address_unknown.request_check import RequestConfig  # noqa: E402

PREFIX = "openshell:resolve:env:v17_"

# Fictional people. Values never appear here, only label names.
RAW_CONFIG = {
    "people": {
        "mira": {
            "firstName": "MIRA_FIRST",
            "lastName": "MIRA_LAST",
            "addressLine1": "MIRA_LINE1",
            "city": "MIRA_CITY",
            "postalOrZip": "MIRA_ZIP",
        },
        "eddie": {
            "firstName": "EDDIE_FIRST",
            "addressLine1": "EDDIE_LINE1",
            "city": "EDDIE_CITY",
            "postalOrZip": "EDDIE_ZIP",
        },
    },
    "sender": {
        "firstName": "SENDER_FIRST",
        "addressLine1": "SENDER_LINE1",
        "city": "SENDER_CITY",
        "postalOrZip": "SENDER_ZIP",
    },
    "fixed_fields": {"countryCode": ["US"]},
    "request_fields": [
        "size",
        "frontHTML",
        "backHTML",
        "description",
        "metadata",
        "mergeVariables",
        "sendDate",
    ],
    "object_fields": ["metadata", "mergeVariables"],
    "template_values": "mergeVariables",
}


def ph(label: str) -> str:
    return PREFIX + label


@pytest.fixture
def config() -> RequestConfig:
    return RequestConfig.from_mapping(RAW_CONFIG)


@pytest.fixture
def order() -> dict:
    return {
        "to": {
            "firstName": ph("MIRA_FIRST"),
            "lastName": ph("MIRA_LAST"),
            "addressLine1": ph("MIRA_LINE1"),
            "city": ph("MIRA_CITY"),
            "postalOrZip": ph("MIRA_ZIP"),
            "countryCode": "US",
        },
        "from": {
            "firstName": ph("SENDER_FIRST"),
            "addressLine1": ph("SENDER_LINE1"),
            "city": ph("SENDER_CITY"),
            "postalOrZip": ph("SENDER_ZIP"),
            "countryCode": "US",
        },
        "size": "6x4",
        "frontHTML": "<p>Happy holidays, {{to.firstName}}!</p>",
    }


@pytest.fixture(autouse=True)
def owned_record(tmp_path, monkeypatch):
    """Every test writes its ownership record to its own folder, never ~."""
    path = tmp_path / "state" / "owned"
    monkeypatch.setenv("ADDRESS_UNKNOWN_OWNED", str(path))
    return path
