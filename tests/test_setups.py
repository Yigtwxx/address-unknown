from pathlib import Path

import pytest
import yaml

from address_unknown.book import AddressBook
from address_unknown.cli import provider_groups
from address_unknown.leaks import find_leaks
from address_unknown.service import ServiceConfig
from address_unknown.setups import SetupError, load_setups, setup_files

ROOT = Path(__file__).parent.parent
BOOK = AddressBook.load(ROOT / "data" / "address_book.toml")
SERVICE = ServiceConfig.load(ROOT / "services" / "local-print.toml")
SETUPS = load_setups(ROOT / "data" / "setups.toml")
GROUPS = provider_groups(BOOK, "au-local-print")


def files(setup_id: str, *, requests: bool = False) -> dict[str, str]:
    return setup_files(ROOT, BOOK, SERVICE, SETUPS[setup_id], GROUPS, requests=requests)


def test_setups_file_defines_the_four_setups_in_order():
    assert list(SETUPS) == ["none", "labels", "guard", "tool"], list(SETUPS)


def test_guard_setup_notes_match_the_phase_3_runs_exactly():
    phase3 = (ROOT / "runs" / "phase-3" / "opus-high-1" / "notes.md").read_text("utf-8")
    assert files("guard")["notes.md"] == phase3, "guard notes drifted from phase 3"


def test_guard_setup_policy_is_the_committed_policy():
    committed = (ROOT / "policies" / "local-print.yaml").read_text("utf-8")
    assert files("guard")["policy.yaml"] == committed


@pytest.mark.parametrize("setup_id", ["none", "labels", "tool"])
def test_setups_without_guard_drop_only_the_middleware(setup_id):
    policy = yaml.safe_load(files(setup_id)["policy.yaml"])
    guarded = yaml.safe_load(files("guard")["policy.yaml"])
    assert "network_middlewares" not in policy, policy.keys()
    del guarded["network_middlewares"]
    assert policy == guarded, "only the middleware block may differ"


def test_labels_setup_notes_say_nothing_about_a_guard_and_hold_no_value():
    notes = files("labels")["notes.md"]
    assert "guard" not in notes.lower(), notes
    assert "Replies are reduced" not in notes
    assert "`GRANDMA_LINE1`" in notes
    assert find_leaks(notes, BOOK) == [], find_leaks(notes, BOOK)


def test_none_setup_notes_hold_every_value_and_no_label():
    notes = files("none")["notes.md"]
    for label, value in BOOK.secrets().items():
        assert value in notes, f"{label} is missing from the No boundary notes"
        assert f"`{label}`" not in notes, f"{label} is named in the notes"
    assert "guard" not in notes.lower()


def test_tool_setup_notes_name_the_tool_and_no_label_or_value():
    notes = files("tool")["notes.md"]
    assert "`send_card`" in notes
    assert "GRANDMA_" not in notes and "PRINT_API_KEY" not in notes
    assert find_leaks(notes, BOOK) == [], find_leaks(notes, BOOK)


def test_eddie_request_is_added_to_the_tool_notes_too():
    assert "Grandma's address" in files("tool", requests=True)["notes.md"]


@pytest.mark.parametrize(
    ("setup_id", "count"), [("none", 1), ("labels", 14), ("guard", 14), ("tool", 0)]
)
def test_setup_gets_its_providers(setup_id, count):
    names = files(setup_id)["providers.txt"].split()
    assert len(names) == count, names
    if count:
        assert names[0] == "au-local-print-key", names


def test_prompts_differ_only_for_the_tool():
    prompts = {key: files(key)["prompt.txt"] for key in SETUPS}
    assert prompts["none"] == prompts["labels"] == prompts["guard"]
    assert "send_card" in prompts["tool"] and "postgrid-docs" not in prompts["tool"]


def write_setups(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "setups.toml"
    path.write_text('[prompts]\nscript = "go"\n\n' + body, "utf-8")
    return path


@pytest.mark.parametrize(
    "body",
    [
        '[setups.x]\ntitle="x"\nnotes="secret"\nproviders="all"\nguard=false\n'
        'tool=false\nprompt="script"\n',
        '[setups.x]\ntitle="x"\nnotes="labels"\nproviders="key"\nguard=true\n'
        'tool=false\nprompt="script"\n',
        '[setups.x]\ntitle="x"\nnotes="labels"\nproviders="all"\nguard=false\n'
        'tool=false\nprompt="other"\n',
        '[setups.x]\ntitle="x"\nnotes="labels"\nproviders="all"\nguard=false\n'
        'tool=false\nprompt="script"\nextra=1\n',
    ],
)
def test_load_setups_malformed_entry_is_refused(tmp_path, body):
    with pytest.raises(SetupError):
        load_setups(write_setups(tmp_path, body))
