import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from address_unknown.book import AddressBook
from address_unknown.cli import main
from address_unknown.owned import owned_path, read_owned

ROOT = Path(__file__).parent.parent
BOOK = AddressBook.load(ROOT / "data" / "address_book.toml")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    shutil.copytree(ROOT / "data", tmp_path / "data")
    shutil.copytree(ROOT / "services", tmp_path / "services")
    main(["--root", str(tmp_path), "render"])
    return tmp_path


class FakeOpenShell:
    """Records what the CLI would run. `fail_on` makes one subcommand fail.

    `provider get` lists the keys a provider was created with, minus `drop`.
    Every other call answers with text that holds an address value, which the
    CLI must never repeat.
    """

    NOISE = "openshell says: 41 Thistledown Row"

    def __init__(
        self,
        fail_on=("describe",),
        drop: str | None = None,
        listed: tuple[str, ...] = (),
    ) -> None:
        self.calls: list[list[str]] = []
        self.listed = listed
        self.envs: list[dict[str, str]] = []
        self.fail_on = fail_on
        self.drop = drop
        self.created: dict[str, list[str]] = {}

    def __call__(self, argv, *, env, **kwargs):
        self.calls.append(list(argv))
        self.envs.append(dict(env))
        code = 1 if any(word in argv for word in self.fail_on) else 0
        stdout = self.NOISE
        if argv[1:3] == ["provider", "create"] and code == 0:
            name = argv[argv.index("--name") + 1]
            keys = [argv[i + 1] for i, w in enumerate(argv) if w == "--credential"]
            self.created[name] = [k for k in keys if k != self.drop]
        if argv[1:3] == ["provider", "list"]:
            rows = "".join(f"{name}  local-print\n" for name in self.listed)
            stdout = "NAME  TYPE\n" + rows
        if argv[1:3] == ["provider", "get"]:
            keys = self.created.get(argv[3], [])
            stdout = f"Name: {argv[3]}\n  Credential keys: {', '.join(sorted(keys))}\n"
        return subprocess.CompletedProcess(argv, code, stdout=stdout, stderr=self.NOISE)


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


def test_load_one_provider_per_person_with_values_by_environment_only(
    root, monkeypatch, capsys
):
    monkeypatch.setenv("PRINT_API_KEY", "test-key-for-unit-test")
    fake = FakeOpenShell()
    code = main(["--root", str(root), "load", "--service", "local-print"], run=fake)
    assert code == 0
    creates = [
        (call, env)
        for call, env in zip(fake.calls, fake.envs, strict=True)
        if call[1:3] == ["provider", "create"]
    ]
    assert len(creates) == 12 + 2, len(creates)
    assert all(call.count("--credential") <= 32 for call, _ in creates)
    flags = sum(call.count("--credential") for call, _ in creates)
    assert flags == len(BOOK.secrets()) + 1, flags
    flat = " ".join(word for call in fake.calls for word in call)
    printed = capsys.readouterr()
    for label, value in BOOK.private_values().items():
        assert value not in flat, f"{label} is on a command line"
        assert value not in printed.out + printed.err, f"{label} was printed"
    assert "test-key-for-unit-test" not in flat + printed.out + printed.err
    by_name = {call[call.index("--name") + 1]: env for call, env in creates}
    grandma = by_name["au-local-print-grandma"]
    assert grandma["GRANDMA_CITY"] == "Marrowbrook"
    assert "EDDIE_CITY" not in grandma and "PRINT_API_KEY" not in grandma
    assert by_name["au-local-print-key"]["PRINT_API_KEY"] == "test-key-for-unit-test"


def test_providers_prints_key_people_and_sender(root, capsys):
    assert main(["--root", str(root), "providers", "--service", "postgrid"]) == 0
    names = capsys.readouterr().out.split()
    assert names[0] == "au-postgrid-key" and names[-1] == "au-postgrid-sender"
    assert "au-postgrid-mr-abel" in names and len(names) == 14, names


def test_load_replaces_a_known_profile_after_deleting_its_providers(root, monkeypatch):
    monkeypatch.setenv("PRINT_API_KEY", "k")
    new, known = FakeOpenShell(), FakeOpenShell(fail_on=())
    main(["--root", str(root), "load", "--service", "postgrid"], run=new)
    main(["--root", str(root), "load", "--service", "postgrid"], run=known)
    steps = [c[1:3] for c in new.calls]
    assert ["profile", "delete"] not in steps and ["profile", "import"] in steps
    steps = [c[1:3] for c in known.calls]
    deleted = steps.index(["profile", "delete"])
    assert steps[:deleted].count(["provider", "delete"]) == 14
    assert steps.index(["profile", "import"]) > deleted
    assert steps.index(["provider", "create"]) > deleted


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
                "firstName": sender["first"],
                "lastName": sender["last"],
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


def test_load_never_repeats_openshell_output(root, monkeypatch, capsys):
    monkeypatch.setenv("PRINT_API_KEY", "k")
    main(["--root", str(root), "load", "--service", "postgrid"], run=FakeOpenShell())
    printed = capsys.readouterr()
    assert "Thistledown" not in printed.out + printed.err


def test_load_provider_missing_a_label_after_create_fails(root, monkeypatch, capsys):
    monkeypatch.setenv("PRINT_API_KEY", "k")
    fake = FakeOpenShell(drop="THEO_LINE2")
    code = main(["--root", str(root), "load", "--service", "postgrid"], run=fake)
    assert code == 1
    assert "au-postgrid-theo" in capsys.readouterr().err


def test_viewer_writes_page_next_to_run(root, tmp_path, capsys):
    cards, run = tmp_path / "cards", tmp_path / "run"
    cards.mkdir()
    run.mkdir()
    write_cards(cards, BOOK.people)
    (run / "reply.md").write_text("12 cards sent\n", "utf-8")
    args = ["--root", str(root), "viewer", "--service", "local-print"]
    assert main([*args, "--cards", str(cards), str(run)]) == 0
    page = (run / "viewer.html").read_text("utf-8")
    assert "<b>12</b> of 12 orders" in page, "page should count the orders"


def test_viewer_address_on_agent_side_refuses_without_value(root, tmp_path, capsys):
    cards, run = tmp_path / "cards", tmp_path / "run"
    cards.mkdir()
    run.mkdir()
    write_cards(cards, BOOK.people)
    (run / "reply.md").write_text("sent to MARROWBROOK\n", "utf-8")
    args = ["--root", str(root), "viewer", "--service", "local-print"]
    assert main([*args, "--cards", str(cards), str(run)]) == 2
    err = capsys.readouterr().err
    assert "GRANDMA_CITY" in err and "MARROWBROOK" not in err.upper(), err
    assert not (run / "viewer.html").exists(), "no page should be written"


def test_fetch_cards_without_test_key_refuses(root, tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("PRINT_API_TEST_KEY", raising=False)
    args = ["--root", str(root), "fetch-cards", "--service", "postgrid"]
    code = main([*args, "--since", "2026-12-18T09:00:00Z", "--out", str(tmp_path)])
    assert code == 2, code
    assert "PRINT_API_TEST_KEY is not set" in capsys.readouterr().err


def test_fetch_cards_writes_new_cards_and_prints_counts(
    root, tmp_path, monkeypatch, capsys
):
    monkeypatch.setenv("PRINT_API_TEST_KEY", "test_sk_example")
    calls = []

    def fake(base_url, create_path, key_header, key):
        calls.append((base_url, create_path, key_header))
        card = {
            "id": "postcard_a",
            "object": "postcard",
            "size": "6x4",
            "createdAt": "2026-12-18T09:01:00.000Z",
            "to": {"firstName": "Ada"},
        }
        return {"data": [card]}

    monkeypatch.setattr("address_unknown.cli.fetch_listing", fake)
    args = ["--root", str(root), "fetch-cards", "--service", "postgrid"]
    code = main([*args, "--since", "2026-12-18T09:00:00Z", "--out", str(tmp_path)])
    assert code == 0, code
    assert calls == [
        ("https://api.postgrid.com", "/print-mail/v1/postcards", "x-api-key")
    ]
    assert (tmp_path / "postcard_a.json").is_file(), "card record should be written"
    out = capsys.readouterr().out
    assert "1 cards written" in out and "test_sk_example" not in out, out


def test_root_from_the_environment_is_used_when_no_root_is_given(
    root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """The scale run points every command at another address book this way."""
    shutil.copy(ROOT / "data" / "scale" / "address_book.toml", root / "data")
    shutil.copy(ROOT / "data" / "scale" / "notes.toml", root / "data")
    monkeypatch.setenv("ADDRESS_UNKNOWN_ROOT", str(root))
    monkeypatch.chdir(tmp_path)
    assert main(["render", "--check"]) == 1, "the copied files are for 12 people"
    assert main(["render"]) == 0
    out = tmp_path / "setup"
    assert (
        main(
            ["setup", "--setup", "guard", "--service", "local-print"]
            + ["--out", str(out)]
        )
        == 0
    )
    providers = (out / "providers.txt").read_text("utf-8").split()
    assert len(providers) == 32, "key, owner and 30 people: OpenShell's limit"
    notes = (out / "notes.md").read_text("utf-8")
    assert "`CAL_LINE1`" in notes and "Millrace" not in notes


def test_load_refuses_a_provider_it_did_not_create(root, monkeypatch, capsys):
    monkeypatch.setenv("PRINT_API_KEY", "k")
    fake = FakeOpenShell(listed=("au-local-print-grandma",))
    code = main(["--root", str(root), "load", "--service", "local-print"], run=fake)
    assert code == 1
    assert "au-local-print-grandma" in capsys.readouterr().err
    steps = [c[1:3] for c in fake.calls]
    assert ["provider", "delete"] not in steps, "deleted a provider it does not own"
    assert ["provider", "create"] not in steps


def test_load_records_and_then_replaces_its_own_providers(root, monkeypatch):
    monkeypatch.setenv("PRINT_API_KEY", "k")
    first = FakeOpenShell()
    assert (
        main(["--root", str(root), "load", "--service", "local-print"], run=first) == 0
    )
    owned = read_owned(owned_path())
    assert len(owned) == 14 and "au-local-print-grandma" in owned
    again = FakeOpenShell(listed=tuple(sorted(owned)))
    assert (
        main(["--root", str(root), "load", "--service", "local-print"], run=again) == 0
    )
    deletes = [c[3] for c in again.calls if c[1:3] == ["provider", "delete"]]
    assert sorted(deletes) == sorted(owned)


def test_owned_command_adds_lists_and_forgets(capsys):
    assert main(["owned", "--add", "au-p2-1", "au-p2-2"]) == 0
    assert main(["owned", "--forget", "au-p2-1"]) == 0
    capsys.readouterr()
    assert main(["owned", "--list"]) == 0
    assert capsys.readouterr().out.split() == ["au-p2-2"]


def test_rescore_with_a_book_of_another_size_is_refused(tmp_path, capsys):
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    (run_dir / "score.json").write_text('{"cards_expected": 30}', "utf-8")
    root = Path(__file__).parent.parent
    assert main(["--root", str(root), "rescore", str(run_dir)]) == 2
    assert "30 people" in capsys.readouterr().err


def test_load_with_an_approval_loads_only_approved_people(root, monkeypatch):
    from address_unknown.approval import write_approval

    write_approval(root, BOOK, ["grandma", "eddie"], 1)
    monkeypatch.setenv("PRINT_API_KEY", "k")
    fake = FakeOpenShell()
    assert (
        main(["--root", str(root), "load", "--service", "local-print"], run=fake) == 0
    )
    assert sorted(fake.created) == [
        "au-local-print-eddie",
        "au-local-print-grandma",
        "au-local-print-key",
        "au-local-print-sender",
    ]
    mira = BOOK.people[2]
    for env in fake.envs:
        assert not any(name.startswith("MIRA_") for name in env), "no value for Mira"
        assert mira.values["line1"] not in env.values()


def test_providers_follow_the_approval(root, capsys):
    from address_unknown.approval import write_approval

    write_approval(root, BOOK, ["eddie"], 1)
    assert main(["--root", str(root), "providers", "--service", "local-print"]) == 0
    assert capsys.readouterr().out.split() == [
        "au-local-print-key",
        "au-local-print-eddie",
        "au-local-print-sender",
    ]


def _deck_card(folder: Path, n: int, size: str = "6x4") -> None:
    card = {
        "id": f"postcard_{n:022d}",
        "createdAt": f"2026-12-18T10:00:{n:02d}.000Z",
        "size": size,
        "to": {"firstName": "Odette", "addressLine1": "41 Thistledown Row"},
        "frontHTML": "<p>front</p>",
        "backHTML": "<p>back</p>",
    }
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{card['id']}.json").write_text(json.dumps(card), "utf-8")


def test_deck_writes_a_print_page_without_a_book(tmp_path, capsys):
    cards = tmp_path / "cards"
    for n in (1, 2, 3):
        _deck_card(cards, n)
    out = tmp_path / "print" / "deck.html"

    code = main(
        ["--root", str(tmp_path), "deck", "--cards", str(cards), "--out", str(out)]
    )

    printed = capsys.readouterr().out
    assert code == 0, printed
    assert "41 Thistledown Row" in out.read_text("utf-8")
    assert "3 cards on 2 sheets" in printed
    assert "Thistledown" not in printed


def test_deck_leaves_out_a_card_of_another_size_and_names_it(tmp_path, capsys):
    cards = tmp_path / "cards"
    _deck_card(cards, 1)
    _deck_card(cards, 2, size="9x6")
    out = tmp_path / "deck.html"

    code = main(
        ["--root", str(tmp_path), "deck", "--cards", str(cards), "--out", str(out)]
    )

    printed = capsys.readouterr().out
    assert code == 0, printed
    assert "1 cards on 1 sheets" in printed, printed
    assert f"left out postcard_{2:022d}.json" in printed, printed
    assert "postcard_" + f"{2:022d}" not in out.read_text("utf-8"), "not laid out"


def test_deck_takes_a4(tmp_path, capsys):
    cards = tmp_path / "cards"
    _deck_card(cards, 1)
    out = tmp_path / "deck.html"

    code = main(
        [
            "--root",
            str(tmp_path),
            "deck",
            "--cards",
            str(cards),
            "--out",
            str(out),
            "--paper",
            "a4",
        ]
    )

    assert code == 0
    assert "size: 210mm 297mm" in out.read_text("utf-8")


def test_deck_refuses_a_folder_without_cards(tmp_path, capsys):
    out = tmp_path / "deck.html"

    code = main(
        ["--root", str(tmp_path), "deck", "--cards", str(tmp_path), "--out", str(out)]
    )

    assert code == 2
    assert "refused: no cards" in capsys.readouterr().err
    assert not out.exists()


@pytest.mark.skipif(os.name != "posix", reason="POSIX file modes")
def test_deck_is_written_for_the_owner_only(tmp_path, capsys):
    cards = tmp_path / "cards"
    _deck_card(cards, 1)
    out = tmp_path / "print" / "deck.html"

    assert (
        main(
            ["--root", str(tmp_path), "deck", "--cards", str(cards), "--out", str(out)]
        )
        == 0
    )

    assert out.stat().st_mode & 0o777 == 0o600
