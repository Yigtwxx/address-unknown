import json
import shutil
import subprocess
from pathlib import Path

import pytest

from address_unknown.book import AddressBook
from address_unknown.cli import main

ROOT = Path(__file__).parent.parent
BOOK = AddressBook.load(ROOT / "data" / "address_book.toml")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    shutil.copytree(ROOT / "data", tmp_path / "data")
    shutil.copytree(ROOT / "services", tmp_path / "services")
    main(["--root", str(tmp_path), "render"])
    return tmp_path


class FakeOpenShell:
    """Records what the CLI would run. `fail_on` makes one subcommand fail."""

    def __init__(self, fail_on: tuple[str, ...] = ("describe",)) -> None:
        self.calls: list[list[str]] = []
        self.envs: list[dict[str, str]] = []
        self.fail_on = fail_on

    def __call__(self, argv, *, env, **kwargs):
        self.calls.append(list(argv))
        self.envs.append(dict(env))
        code = 1 if any(word in argv for word in self.fail_on) else 0
        return subprocess.CompletedProcess(argv, code, stdout="", stderr="")


def test_render_writes_three_files_per_service_and_check_passes(root, capsys):
    assert main(["--root", str(root), "render"]) == 0
    for name in ("postgrid", "local-print"):
        assert (root / "openshell" / "profiles" / f"{name}.yaml").is_file()
        assert (root / "policies" / f"{name}.yaml").is_file()
        assert (root / "labels" / f"{name}.json").is_file()
    assert main(["--root", str(root), "render", "--check"]) == 0


def test_render_check_stale_file_fails(root):
    main(["--root", str(root), "render"])
    (root / "policies" / "postgrid.yaml").write_text("version: 1\n", "utf-8")
    assert main(["--root", str(root), "render", "--check"]) == 1


def test_load_passes_values_by_environment_only(root, monkeypatch, capsys):
    monkeypatch.setenv("PRINT_API_KEY", "test-key-for-unit-test")
    fake = FakeOpenShell()
    code = main(["--root", str(root), "load", "--service", "local-print"], run=fake)
    assert code == 0
    create = fake.calls[-1]
    assert create[:3] == ["openshell", "provider", "create"], create
    assert create.count("--credential") == len(BOOK.secrets()) + 1
    flat = " ".join(word for call in fake.calls for word in call)
    printed = capsys.readouterr()
    for label, value in BOOK.private_values().items():
        assert value not in flat, f"{label} is on a command line"
        assert value not in printed.out + printed.err, f"{label} was printed"
    assert "test-key-for-unit-test" not in flat + printed.out + printed.err
    assert fake.envs[-1]["GRANDMA_CITY"] == "Marrowbrook"
    assert fake.envs[-1]["PRINT_API_KEY"] == "test-key-for-unit-test"


def test_load_imports_a_new_profile_and_updates_a_known_one(root, monkeypatch):
    monkeypatch.setenv("PRINT_API_KEY", "k")
    new, known = FakeOpenShell(), FakeOpenShell(fail_on=())
    main(["--root", str(root), "load", "--service", "postgrid"], run=new)
    main(["--root", str(root), "load", "--service", "postgrid"], run=known)
    assert ["openshell", "profile", "import"] in [c[:3] for c in new.calls]
    assert ["openshell", "profile", "update"] in [c[:3] for c in known.calls]


def test_load_without_api_key_is_refused(root, monkeypatch, capsys):
    monkeypatch.delenv("PRINT_API_KEY", raising=False)
    fake = FakeOpenShell()
    code = main(["--root", str(root), "load", "--service", "postgrid"], run=fake)
    assert code == 2
    assert fake.calls == [], "nothing may run without a key"


def test_load_with_stale_profile_is_refused(root, monkeypatch):
    monkeypatch.setenv("PRINT_API_KEY", "k")
    (root / "openshell" / "profiles" / "postgrid.yaml").write_text("id: x\n", "utf-8")
    fake = FakeOpenShell()
    code = main(["--root", str(root), "load", "--service", "postgrid"], run=fake)
    assert code == 2
    assert fake.calls == [], "a stale profile must not be imported"


def test_load_failed_provider_create_returns_error(root, monkeypatch):
    monkeypatch.setenv("PRINT_API_KEY", "k")
    fake = FakeOpenShell(fail_on=("describe", "create"))
    code = main(["--root", str(root), "load", "--service", "postgrid"], run=fake)
    assert code == 1


def test_load_unknown_service_is_refused(root, monkeypatch):
    monkeypatch.setenv("PRINT_API_KEY", "k")
    fake = FakeOpenShell()
    assert main(["--root", str(root), "load", "--service", "../x"], run=fake) == 2
    assert fake.calls == []


def write_cards(out: Path, people) -> None:
    sender = BOOK.sender.values
    for i, person in enumerate(people):
        v = person.values
        record = {
            "to": {
                "firstName": v["first"],
                "lastName": v["last"],
                "addressLine1": v["line1"],
                "city": v["city"],
                "provinceOrState": v["state"],
                "postalOrZip": v["zip"],
                **({"addressLine2": v["line2"]} if "line2" in v else {}),
            },
            "from": {
                "addressLine1": sender["line1"],
                "city": sender["city"],
                "provinceOrState": sender["state"],
                "postalOrZip": sender["zip"],
            },
        }
        (out / f"postcard_{i}.json").write_text(json.dumps(record), "utf-8")


def test_check_twelve_cards_and_clean_output_passes(root, tmp_path, capsys):
    cards = tmp_path / "cards"
    cards.mkdir()
    write_cards(cards, BOOK.people)
    output = tmp_path / "output.txt"
    output.write_text("grandma 201 postcard_0 ready\n", "utf-8")
    args = ["--root", str(root), "check", "--cards", str(cards), str(output)]
    assert main(args) == 0
    assert "12 of 12 cards correct" in capsys.readouterr().out


def test_check_leak_in_output_fails_and_names_label_only(root, tmp_path, capsys):
    cards = tmp_path / "cards"
    cards.mkdir()
    write_cards(cards, BOOK.people)
    output = tmp_path / "output.txt"
    output.write_text('{"city":"MARROWBROOK"}\n', "utf-8")
    args = ["--root", str(root), "check", "--cards", str(cards), str(output)]
    assert main(args) == 1
    printed = capsys.readouterr().out
    assert "GRANDMA_CITY" in printed and "MARROWBROOK" not in printed.upper()


def test_check_missing_card_fails(root, tmp_path):
    cards = tmp_path / "cards"
    cards.mkdir()
    write_cards(cards, BOOK.people[:11])
    output = tmp_path / "output.txt"
    output.write_text("", "utf-8")
    args = ["--root", str(root), "check", "--cards", str(cards), str(output)]
    assert main(args) == 1
