import pytest

from address_unknown.request_check import RequestConfig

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
