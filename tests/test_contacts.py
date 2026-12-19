import csv
import io
import os
import re
import stat
import sys
import tomllib
from collections import Counter
from pathlib import Path

import pytest

from address_unknown.book import AddressBook
from address_unknown.cli import main
from address_unknown.contacts import (
    ContactsError,
    book_dir,
    import_contacts,
    write_book,
)

ROOT = Path(__file__).parent.parent
DEMO = (ROOT / "data" / "demo-contacts.csv").read_text("utf-8")
SENDER = "Owen Hartwell"
# Column labels and other words that are not about a person.
GENERIC = {"Home", "Work", "Other", "Mobile", "* myContacts", "* Home"}


def csv_values(text: str) -> set[str]:
    rows = list(csv.reader(io.StringIO(text.lstrip("\ufeff"), newline="")))
    return {
        cell.strip()
        for row in rows[1:]
        for cell in row
        if len(cell.strip()) >= 3 and cell.strip() not in GENERIC
    }


def older_headers(text: str) -> str:
    header, _, rest = text.partition("\n")
    header = header.replace("First Name", "Given Name")
    header = header.replace("Last Name", "Family Name")
    header = re.sub(r"(Address \d+) - Label", r"\1 - Type", header)
    return f"{header}\n{rest}"


def test_demo_imports_four_people_and_reports_each_skip() -> None:
    imported = import_contacts(DEMO, SENDER, with_notes=False)
    reasons = Counter(reason for _, reason in imported.report)
    assert reasons == {
        "ambiguous_address": 1,
        "missing_field": 1,
        "unsupported_country": 1,
        "unsupported_region": 1,
        "zip_shortened": 1,
        "nickname_replaced": 1,
    }
    people = imported.book["people"]
    assert [p["id"] for p in people] == ["p01", "p02", "p03", "p04"]
    book = AddressBook.from_mapping(imported.book)
    assert [p.nickname for p in book.people] == [
        "Aunt Goldie",
        "Tobias",
        "Clem",
        "Barnaby",
    ]
    assert book.people[0].values["zip"] == "05141"
    assert book.people[1].values["state"] == "ME"
    assert book.people[2].values["line2"] == "Apt 4B"
    assert book.people[3].values["state"] == "CO"
    assert book.sender.values["first"] == "Owen"
    assert imported.facts == {}


def test_report_names_rows_in_order() -> None:
    imported = import_contacts(DEMO, SENDER, with_notes=False)
    assert imported.report == sorted(imported.report)
    assert (6, "nickname_replaced") in imported.report
    assert (7, "ambiguous_address") in imported.report


def test_older_header_set_imports_the_same_people() -> None:
    current = import_contacts(DEMO, SENDER, with_notes=True)
    older = import_contacts(older_headers(DEMO), SENDER, with_notes=True)
    assert older.book == current.book
    assert older.facts == current.facts
    assert older.report == current.report


def test_bom_crlf_and_quoted_multiline_street() -> None:
    plain = import_contacts(DEMO, SENDER, with_notes=False)
    windows = "\ufeff" + DEMO.replace("\n", "\r\n")
    assert import_contacts(windows, SENDER, with_notes=False).book == plain.book


def test_unknown_header_refused() -> None:
    with pytest.raises(ContactsError, match="header_unrecognised"):
        import_contacts("Name,Phone\nA,1\n", SENDER, with_notes=False)


def test_sender_not_found_and_ambiguous_refuse() -> None:
    with pytest.raises(ContactsError, match="sender_not_found"):
        import_contacts(DEMO, "Nobody Here", with_notes=False)
    sender_row = DEMO.partition("\n")[2].split("\nMarigold", 1)[0]
    with pytest.raises(ContactsError, match="sender_ambiguous"):
        import_contacts(f"{DEMO}{sender_row}\n", "  owen   HARTWELL ", with_notes=False)


def test_sender_unusable_refused() -> None:
    broken = DEMO.replace("5 Quarry Road,Fictionville,", "5 Quarry Road,,", 1)
    with pytest.raises(ContactsError, match="sender_unusable"):
        import_contacts(broken, SENDER, with_notes=False)


def _many(count: int) -> str:
    header = (
        "First Name,Last Name,Address 1 - Label,Address 1 - Street,"
        "Address 1 - City,Address 1 - Region,Address 1 - Postal Code\n"
    )
    rows = ["Owen,Hartwell,Home,5 Quarry Road,Fictionville,VT,05001"]
    letters = "abcdefghijklmnopqrstuvwxyz"
    for i in range(count):
        first = f"Kit{letters[i % 26]}{'xyz'[i // 26]}"
        rows.append(
            f"{first},Brambleton,Home,{i + 10} Elmwood Road,Testburg,OH,4{i:04d}"
        )
    return header + "\n".join(rows) + "\n"


def test_thirty_one_recipients_refused() -> None:
    assert (
        len(import_contacts(_many(30), SENDER, with_notes=False).book["people"]) == 30
    )
    with pytest.raises(ContactsError, match="too_many_recipients"):
        import_contacts(_many(31), SENDER, with_notes=False)


def test_duplicate_nicknames_are_numbered() -> None:
    record = "Marigold" + DEMO.split("\nMarigold", 1)[1].split("\nTobias", 1)[0]
    twin = record.replace("Marigold,,Penhallow", "Rosemary,,Penhallow")
    twin = twin.replace("18 Lanternfield Lane", "20 Lanternfield Lane")
    imported = import_contacts(f"{DEMO}{twin}\n", SENDER, with_notes=False)
    nicknames = [p["nickname"] for p in imported.book["people"]]
    assert nicknames.count("Aunt Goldie") == 1
    assert "Aunt Goldie (2)" in nicknames


def test_note_with_a_city_is_dropped_and_never_written(tmp_path: Path) -> None:
    imported = import_contacts(DEMO, SENDER, with_notes=True)
    assert (4, "note_dropped") in imported.report
    assert set(imported.facts) == {"p01"}
    write_book(tmp_path / "book", imported, ROOT)
    notes = (tmp_path / "book" / "data" / "notes.toml").read_text("utf-8")
    assert "duneport" not in notes.casefold()
    assert "stollen" in notes
    with (tmp_path / "book" / "data" / "notes.toml").open("rb") as handle:
        assert set(tomllib.load(handle)) == {"facts"}


def test_notes_left_out_without_the_flag() -> None:
    assert import_contacts(DEMO, SENDER, with_notes=False).facts == {}


def test_report_never_holds_a_value() -> None:
    imported = import_contacts(DEMO, SENDER, with_notes=True)
    shown = repr(imported.report) + repr(imported)
    for value in csv_values(DEMO):
        assert value.casefold() not in shown.casefold(), value


def test_write_book_renders_the_services(tmp_path: Path) -> None:
    imported = import_contacts(DEMO, SENDER, with_notes=False)
    write_book(tmp_path / "book", imported, ROOT)
    book = AddressBook.load(tmp_path / "book" / "data" / "address_book.toml")
    assert [p.id for p in book.people] == ["p01", "p02", "p03", "p04"]
    assert (tmp_path / "book" / "data" / "setups.toml").is_file()
    assert (tmp_path / "book" / "services" / "local-print.toml").is_file()
    assert (tmp_path / "book" / "policies" / "local-print.yaml").is_file()
    assert (tmp_path / "book" / "labels" / "local-print.json").is_file()


def test_book_dir_follows_the_environment(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ADDRESS_UNKNOWN_BOOKS", str(tmp_path / "books"))
    assert book_dir("default") == tmp_path / "books" / "default"
    monkeypatch.delenv("ADDRESS_UNKNOWN_BOOKS")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    assert book_dir("x") == tmp_path / "data" / "address-unknown" / "books" / "x"
    with pytest.raises(ContactsError):
        book_dir("../escape")


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX file modes")
def test_cli_import_writes_private_files(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ADDRESS_UNKNOWN_BOOKS", str(tmp_path / "books"))
    csv_path = tmp_path / "contacts.csv"
    csv_path.write_text(DEMO, "utf-8")
    code = main(["--root", str(ROOT), "import", str(csv_path), "--sender", SENDER])
    assert code == 0
    directory = tmp_path / "books" / "default"
    for path in [directory, *directory.rglob("*")]:
        mode = stat.S_IMODE(os.stat(path).st_mode)
        assert mode == (0o700 if path.is_dir() else 0o600), path


def test_cli_import_prints_no_value(monkeypatch, tmp_path: Path, capsys) -> None:
    monkeypatch.setenv("ADDRESS_UNKNOWN_BOOKS", str(tmp_path / "books"))
    csv_path = tmp_path / "contacts.csv"
    csv_path.write_text(DEMO, "utf-8")
    argv = ["--root", str(ROOT), "import", str(csv_path), "--sender", SENDER]
    assert main([*argv, "--notes"]) == 0
    out = capsys.readouterr()
    printed = (out.out + out.err).replace(str(tmp_path), "")
    for value in csv_values(DEMO):
        assert value.casefold() not in printed.casefold(), value
    assert "imported 4 people" in out.out
    assert "row 3: zip_shortened" in out.out
    assert "p01: row 3" in out.out, out.out
    # A second import refuses to replace the book unless asked to.
    assert main(argv) == 2
    assert main([*argv, "--force"]) == 0


def test_force_drops_an_old_approval(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ADDRESS_UNKNOWN_BOOKS", str(tmp_path / "books"))
    csv_path = tmp_path / "contacts.csv"
    csv_path.write_text(DEMO, "utf-8")
    argv = ["--root", str(ROOT), "import", str(csv_path), "--sender", SENDER]
    assert main(argv) == 0
    directory = tmp_path / "books" / "default"
    (directory / "approval.toml").write_text("batch = 'x'\n", "utf-8")
    (directory / "runs" / "kept").mkdir(parents=True)
    assert main([*argv, "--force"]) == 0
    assert not (directory / "approval.toml").exists()
    assert (directory / "runs" / "kept").is_dir()


def test_cli_import_refuses_an_unknown_file(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ADDRESS_UNKNOWN_BOOKS", str(tmp_path / "books"))
    csv_path = tmp_path / "contacts.csv"
    csv_path.write_text("Name,Phone\nA,1\n", "utf-8")
    argv = ["--root", str(ROOT), "import", str(csv_path), "--sender", SENDER]
    assert main(argv) == 2
    assert not (tmp_path / "books" / "default").exists()


def test_note_cut_at_the_limit_is_screened_whole() -> None:
    # Another person's city starts five characters before the cut.
    long_note = "a" * 294 + " Duneport and the harbour"
    text = DEMO.replace("Bakes stollen for the whole street every December.", long_note)
    imported = import_contacts(text, SENDER, with_notes=True)
    assert (3, "note_dropped") in imported.report, imported.report
    assert "dunep" not in repr(imported.facts.values()).casefold()


@pytest.mark.parametrize(
    "country", ["United States of America", "U.S.", "U.S.A.", "u.s.a"]
)
def test_other_spellings_of_the_united_states_are_accepted(country: str) -> None:
    text = DEMO.replace(",United States,", f",{country},", 1)
    assert ",United States," in DEMO
    imported = import_contacts(text, SENDER, with_notes=False)
    assert (3, "unsupported_country") not in imported.report, imported.report
    assert len(imported.book["people"]) == 4


def li_twin() -> str:
    """Marigold's row for a new person whose last name, Li, is part of words
    in the notes' own text."""
    record = "Marigold" + DEMO.split("\nMarigold", 1)[1].split("\nTobias", 1)[0]
    twin = record.replace("Marigold,,Penhallow", "Mei,,Li")
    twin = twin.replace("Aunt Goldie", "Auntie Mei")
    return twin.replace("18 Lanternfield Lane", "20 Lanternfield Lane")


def test_import_drops_a_row_the_notes_would_reveal(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ADDRESS_UNKNOWN_BOOKS", str(tmp_path / "books"))
    csv_path = tmp_path / "contacts.csv"
    csv_path.write_text(f"{DEMO}{li_twin()}\n", "utf-8")
    argv = ["--root", str(ROOT), "import", str(csv_path), "--sender", SENDER]
    assert main(argv) == 0
    directory = tmp_path / "books" / "default"
    book = AddressBook.load(directory / "data" / "address_book.toml")
    assert "Li" not in {p.values["last"] for p in book.people}
    assert len(book.people) == 4
    out = tmp_path / "setup"
    for setup in ("none", "labels", "guard", "tool"):
        code = main(
            [
                "--root",
                str(directory),
                "setup",
                "--setup",
                setup,
                "--service",
                "local-print",
                "--out",
                str(out),
            ]
        )
        assert code == 0, setup


def test_import_reports_the_row_the_notes_would_reveal(
    monkeypatch, tmp_path: Path, capsys
) -> None:
    monkeypatch.setenv("ADDRESS_UNKNOWN_BOOKS", str(tmp_path / "books"))
    csv_path = tmp_path / "contacts.csv"
    csv_path.write_text(f"{DEMO}{li_twin()}\n", "utf-8")
    argv = ["--root", str(ROOT), "import", str(csv_path), "--sender", SENDER]
    assert main(argv) == 0
    assert "row 11: value_in_notes" in capsys.readouterr().out


def test_import_with_no_row_left_still_prints_the_report(
    monkeypatch, tmp_path: Path, capsys
) -> None:
    monkeypatch.setenv("ADDRESS_UNKNOWN_BOOKS", str(tmp_path / "books"))
    csv_path = tmp_path / "contacts.csv"
    # Only the sender's row and Ingrid's (Norway) are left.
    rows = list(csv.reader(io.StringIO(DEMO, newline="")))
    kept = [rows[0], *(r for r in rows[1:] if r[0] in {"Owen", "Ingrid"})]
    buffer = io.StringIO()
    csv.writer(buffer, lineterminator="\n").writerows(kept)
    csv_path.write_text(buffer.getvalue(), "utf-8")
    argv = ["--root", str(ROOT), "import", str(csv_path), "--sender", SENDER]
    assert main(argv) == 2
    out = capsys.readouterr()
    assert "unsupported_country" in out.out
    assert "no_recipients" in out.err
    assert not (tmp_path / "books" / "default").exists()


def test_setup_refusal_names_the_people_not_their_values(
    tmp_path: Path, capsys
) -> None:
    # Written without the import's own check, as a book from an older import.
    imported = import_contacts(f"{DEMO}{li_twin()}\n", SENDER, with_notes=False)
    write_book(tmp_path / "book", imported, ROOT)
    argv = ["--root", str(tmp_path / "book"), "setup", "--setup", "guard"]
    code = main([*argv, "--service", "local-print", "--out", str(tmp_path / "s")])
    assert code == 2
    err = capsys.readouterr().err
    assert "p05" in err, err
    assert "li" not in err.replace("value", "").replace("import", "").casefold()
