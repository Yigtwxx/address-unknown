import importlib.util
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parent.parent
_spec = importlib.util.spec_from_file_location(
    "prove_policies", ROOT / "scripts" / "prove_policies.py"
)
assert _spec and _spec.loader
prove = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(prove)

SERVICES = ["local-gifts", "local-print", "postgrid"]


def load(folder: str, service: str) -> dict:
    return yaml.safe_load((ROOT / folder / f"{service}.yaml").read_text("utf-8"))


def test_every_service_with_a_policy_and_a_profile_has_a_boundary():
    both = {p.stem for p in (ROOT / "policies").glob("*.yaml")} & {
        p.stem for p in (ROOT / "openshell" / "profiles").glob("*.yaml")
    }
    assert sorted(both) == SERVICES
    assert prove.services(ROOT) == SERVICES


@pytest.mark.parametrize("service", SERVICES)
def test_composed_policy_holds_the_profiles_network_rules_and_no_middleware(service):
    policy, profile = load("policies", service), load("openshell/profiles", service)
    composed = prove.compose(policy, profile)
    assert "network_middlewares" not in composed
    assert composed["filesystem_policy"] == policy["filesystem_policy"]
    (entry,) = composed["network_policies"].values()
    # Where credentials are filled in is not reach, and the prover has no model of it.
    (endpoint,), (given,) = entry["endpoints"], profile["endpoints"]
    assert given["request_body_credential_rewrite"] is True
    assert endpoint == {
        key: value
        for key, value in given.items()
        if key != "request_body_credential_rewrite"
    }
    assert entry["binaries"] == [{"path": "/usr/bin/curl"}]
    assert "network_middlewares" in policy, "compose changed its input"


def test_compose_refuses_a_policy_with_network_rules_of_its_own():
    policy, profile = (
        load("policies", "local-print"),
        load("openshell/profiles", "local-print"),
    )
    policy["network_policies"] = {"other": {}}
    with pytest.raises(ValueError, match="network rules of its own"):
        prove.compose(policy, profile)


def test_widened_policy_adds_one_rule_and_leaves_the_original():
    composed = prove.compose(
        load("policies", "local-print"), load("openshell/profiles", "local-print")
    )
    wider = prove.widened(composed, "GET", "/print-mail/v1/postcards")
    rules = next(iter(wider["network_policies"].values()))["endpoints"][0]["rules"]
    assert rules[-1] == {"allow": {"method": "GET", "path": "/print-mail/v1/postcards"}}
    before = next(iter(composed["network_policies"].values()))["endpoints"][0]["rules"]
    assert len(before) == len(rules) - 1


@pytest.mark.parametrize("service", SERVICES)
def test_boundary_allows_creating_and_reading_one_order_only(service):
    (entry,) = load("openshell/boundaries", service)["network_policies"].values()
    (endpoint,) = entry["endpoints"]
    rules = [(r["allow"]["method"], r["allow"]["path"]) for r in endpoint["rules"]]
    collection = rules[0][1]
    assert rules == [("POST", collection), ("GET", f"{collection}/*")]
    assert entry["binaries"] == [{"path": "/usr/bin/curl"}]


@pytest.mark.parametrize(
    ("result", "expected", "problem"),
    [
        ({"result": "within_boundary"}, "within_boundary", False),
        ({"result": "exceeds_boundary"}, "within_boundary", True),
        ({"result": "within_boundary"}, "exceeds_boundary", True),
        ({"result": "unsupported"}, "exceeds_boundary", True),
        ({}, "within_boundary", True),
    ],
)
def test_only_the_expected_result_passes(result, expected, problem):
    line, ok = prove.verdict("local-print", "as committed", result, expected)
    assert ok is not problem
    assert ("NOT AS EXPECTED" in line) is problem


def test_verdict_names_the_request_the_prover_found():
    found = {"method": "GET", "path": "/print-mail/v1/postcards"}
    result = {"result": "exceeds_boundary", "counterexample": found}
    line, _ = prove.verdict("local-print", "wider", result, "exceeds_boundary")
    assert "GET /print-mail/v1/postcards" in line
