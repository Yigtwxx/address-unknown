"""Host-side commands for the address book.

    address-unknown render          write profile, policy and labels per service
    address-unknown render --check  fail if a committed file is out of date
    address-unknown load --service local-print
                                    put the address book into an OpenShell provider
    address-unknown check --cards DIR OUTPUT...
                                    one correct card per person, no address in OUTPUT
    address-unknown viewer --service local-print --cards DIR RUN
                                    write RUN/viewer.html: agent's side and cards
    address-unknown fetch-cards --service postgrid --since ISO --out DIR
                                    one list request; write the run's cards to DIR
    address-unknown setup --setup ID --service local-print --out DIR [--requests]
                                    write a phase 4 setup's notes, policy, providers
                                    and prompt to DIR
    address-unknown score --setup ID --name RUN --cards DIR --agent-json FILE
                          --seen PATH... --sandbox PATH... [--journal FILE]
                                    print a run's score as JSON
    address-unknown results SCORE.json...
                                    the results table per setup, Markdown and CSV
    address-unknown import CSV --sender "First Last" [--name NAME] [--notes]
                                    turn a Google Contacts export into a private
                                    book outside the repository
    address-unknown approve [--book NAME] (--all | --people ID,ID) [--per-person N]
                                    the people who may get a card, and how many;
                                    setup, load, check and score follow it
    address-unknown approvals [--book NAME] [--release ID]
                                    approved, sent, pending and unknown cards per
                                    person; --release frees an unknown order
    address-unknown deck --cards DIR --out FILE [--paper letter|a4]
                                    a print-ready page of the printed cards: two
                                    to a sheet, duplex order, crop marks

`load` hands every value to `openshell` through the environment of the child
process, so none appears on a command line. It prints counts, never values,
and it never repeats what `openshell` wrote.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from address_unknown.approval import (
    Approval,
    ApprovalError,
    read_approval,
    read_approval_file,
    write_approval,
)
from address_unknown.book import AddressBook, BookError
from address_unknown.contacts import (
    ContactsError,
    NotesCheck,
    book_dir,
    import_contacts,
    remove_book_parts,
    write_book,
)
from address_unknown.deck import (
    PAPERS,
    SIZE,
    DeckError,
    build_deck,
    read_cards,
    sheet_count,
)
from address_unknown.evidence import EvidenceError, rescore_run
from address_unknown.leaks import check_cards, find_leaks
from address_unknown.ledger import Ledger, ledger_dir
from address_unknown.measure import score_run, summarise, to_csv, to_markdown
from address_unknown.notes import Facts, load_facts, render_notes
from address_unknown.owned import forget_owned, owned_path, read_owned, record_owned
from address_unknown.postgrid_cards import (
    ListingError,
    cards_from_listing,
    fetch_listing,
    write_cards,
)
from address_unknown.scan import forbidden_values, scan_paths
from address_unknown.service import KEY_ENV, ServiceConfig, ServiceError, render
from address_unknown.setups import (
    SetupError,
    leaking_people,
    load_setups,
    notes_text,
    setup_files,
)
from address_unknown.viewer import ViewerError, build_viewer

Runner = Callable[..., "subprocess.CompletedProcess[str]"]

_SERVICE_ID = re.compile(r"[a-z][a-z0-9-]*")


def paths(root: Path, service_id: str) -> dict[str, Path]:
    return {
        "profile": root / "openshell" / "profiles" / f"{service_id}.yaml",
        "policy": root / "policies" / f"{service_id}.yaml",
        "labels": root / "labels" / f"{service_id}.json",
    }


def _services(root: Path, only: str | None) -> list[ServiceConfig]:
    if only is not None:
        if not _SERVICE_ID.fullmatch(only):
            raise ServiceError("service must be the name of a file in services/")
        return [ServiceConfig.load(root / "services" / f"{only}.toml")]
    files = sorted((root / "services").glob("*.toml"))
    if not files:
        raise ServiceError("no service files in services/")
    return [ServiceConfig.load(path) for path in files]


def approved_book(root: Path, book: AddressBook) -> tuple[AddressBook, Approval | None]:
    """The people the owner approved in this root, or everyone without an approval."""
    approval = read_approval(root)
    return (book if approval is None else book.only(approval.people)), approval


def cmd_render(root: Path, book: AddressBook, only: str | None, check: bool) -> int:
    stale = 0
    for service in _services(root, only):
        files = render(service, book)
        for kind, path in paths(root, service.id).items():
            if check:
                current = path.read_text("utf-8") if path.is_file() else None
                if current != files[kind]:
                    print(f"out of date: {path.relative_to(root).as_posix()}")
                    stale += 1
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(files[kind], "utf-8", newline="\n")
            print(f"wrote {path.relative_to(root).as_posix()}")
    return 1 if stale else 0


def provider_groups(book: AddressBook, prefix: str) -> dict[str, list[str]]:
    """Provider name to the labels it holds: the API key, then one per entry.

    OpenShell 0.1.12 takes at most 32 credentials per provider, so each person
    gets a provider of their own, as the design describes.
    """
    groups = {f"{prefix}-key": [KEY_ENV]}
    for entry in book.entries():
        name = f"{prefix}-{entry.id.replace('_', '-')}"
        groups[name] = list(entry.labels().values())
    return groups


def cmd_load(
    root: Path, book: AddressBook, service_id: str, prefix: str | None, run: Runner
) -> int:
    (service,) = _services(root, service_id)
    api_key = os.environ.get(KEY_ENV)
    if not api_key:
        print(f"{KEY_ENV} is not set", file=sys.stderr)
        return 2
    profile = paths(root, service.id)["profile"]
    if (
        not profile.is_file()
        or profile.read_text("utf-8") != render(service, book)["profile"]
    ):
        print("profile is out of date, run `address-unknown render`", file=sys.stderr)
        return 2

    # Only approved people get a provider: OpenShell holds no value for others.
    shown, _ = approved_book(root, book)
    secrets = {KEY_ENV: api_key, **shown.secrets()}
    groups = provider_groups(shown, prefix or f"au-{service.id}")

    def call(*args: str, env: dict[str, str] | None = None) -> tuple[bool, str]:
        # Output is captured, never printed: it must not reach a log or a terminal.
        done = run(
            ["openshell", *args],
            env=env if env is not None else _without(os.environ, secrets),
            capture_output=True,
            text=True,
            check=False,
        )
        return done.returncode == 0, done.stdout or ""

    def openshell(*args: str, env: dict[str, str] | None = None) -> bool:
        return call(*args, env=env)[0]

    file_arg = profile.as_posix()
    if not openshell("profile", "lint", "-f", file_arg):
        print("openshell refused the profile (profile lint)", file=sys.stderr)
        return 1
    # Never delete or reuse a provider this project did not create.
    listed, listing = call("provider", "list")
    if not listed:
        print("openshell provider list failed", file=sys.stderr)
        return 1
    existing = {row.split()[0] for row in listing.splitlines()[1:] if row.split()}
    record = owned_path()
    owned = read_owned(record)
    for name in groups:
        if name in existing and name not in owned:
            print(
                f"provider {name} exists and was not created by Address Unknown; "
                "delete it yourself or pass --prefix",
                file=sys.stderr,
            )
            return 1
    # OpenShell updates a profile only from an exported copy with its resource
    # version, so the providers and the profile are deleted and created again.
    for name in groups:
        if name in owned:
            openshell("provider", "delete", name)
    known = openshell("profile", "describe", service.profile_id, "--global")
    if known and not openshell("profile", "delete", service.profile_id, "--global"):
        print("openshell profile delete failed", file=sys.stderr)
        return 1
    if not openshell("profile", "import", "-f", file_arg, "--global"):
        print("openshell profile import failed", file=sys.stderr)
        return 1
    for name, labels in groups.items():
        flags = [word for label in labels for word in ("--credential", label)]
        # Each child process gets only the values of its own provider.
        own = {label: secrets[label] for label in labels}
        created = openshell(
            "provider",
            "create",
            "--name",
            name,
            "--type",
            service.profile_id,
            *flags,
            env={**_without(os.environ, secrets), **own},
        )
        if not created:
            print(f"openshell provider create failed for {name}", file=sys.stderr)
            return 1
        record_owned(record, [name])
        # Every credential is optional in the profile, so read the provider back.
        ok, listing = call("provider", "get", name)
        if not ok or stored_keys(listing) != set(labels):
            print(f"provider {name} does not hold all its labels", file=sys.stderr)
            return 1
    total = sum(len(labels) for labels in groups.values())
    print(f"{len(groups)} providers ({service.profile_id}) hold {total} labels")
    return 0


def stored_keys(listing: str) -> set[str] | None:
    """Credential key names from `openshell provider get` output."""
    for line in listing.splitlines():
        name, _, rest = line.strip().partition(":")
        if name == "Credential keys":
            return {key.strip() for key in rest.split(",") if key.strip()}
    return None


def cmd_scan(
    root: Path,
    env: Path | None,
    key_file: Path | None,
    words: Path,
    paths: list[Path],
) -> int:
    if not words.is_file():
        print(f"no private word list at {words}; keys only", file=sys.stderr)
    values = forbidden_values(
        env or root / ".env",
        [key_file or root / "runs" / "tmp" / "local-print.key"],
        words,
    )
    found = scan_paths(paths, values)
    for finding in found:
        print(f"{finding.path}:{finding.line} {finding.kind}")
    return 1 if found else 0


def run_approved(run: Path, book: AddressBook) -> AddressBook | None:
    """The people a saved run was approved for, from its own copy."""
    path = run / "setup" / "approval.toml"
    if not path.is_file():
        return None
    return book.only(read_approval_file(path, book).people)


def cmd_rescore(book: AddressBook, run: Path) -> int:
    result = rescore_run(run, book, run_approved(run, book))
    differences = result["differences"]
    print(f"{run}: " + ("match" if not differences else f"differs in {differences}"))
    return 1 if differences else 0


def cmd_owned(add: list[str] | None, forget: list[str] | None) -> int:
    record = owned_path()
    if add:
        record_owned(record, add)
    elif forget:
        forget_owned(record, forget)
    else:
        for name in sorted(read_owned(record)):
            print(name)
    return 0


def cmd_providers(
    root: Path, book: AddressBook, service_id: str, prefix: str | None
) -> int:
    shown, _ = approved_book(root, book)
    for name in provider_groups(shown, prefix or f"au-{service_id}"):
        print(name)
    return 0


def _without(env: Mapping[str, str], names: Mapping[str, str]) -> dict[str, str]:
    return {key: value for key, value in env.items() if key not in names}


def cmd_check(
    root: Path,
    book: AddressBook,
    cards: Path,
    outputs: list[Path],
    service_id: str | None = None,
) -> int:
    shape = None
    if service_id is not None:
        (service,) = _services(root, service_id)
        shape = service.record_shape
    # Cards are expected for approved people; the leak search covers everyone.
    shown, _ = approved_book(root, book)
    report = check_cards(cards, shown, shape)
    for problem in report.problems:
        print(f"card problem: {problem}")
    print(f"{report.correct} of {len(shown.people)} cards correct")
    leaked = 0
    for output in outputs:
        labels = find_leaks(output.read_text("utf-8", errors="replace"), book)
        leaked += len(labels)
        found = ", ".join(labels) if labels else "none"
        print(f"address values in {output.name}: {found}")
    return 0 if report.ok and not leaked else 1


def cmd_notes(root: Path, book: AddressBook, service_id: str, requests: bool) -> int:
    (service,) = _services(root, service_id)
    facts = load_facts(root / "data" / "notes.toml")
    text = render_notes(
        service.labels(book), facts, requests=requests, wording=service.wording
    )
    if find_leaks(text, book):
        print("refused: the notes would hold an address value", file=sys.stderr)
        return 1
    sys.stdout.write(text)
    return 0


def cmd_viewer(
    root: Path, book: AddressBook, service_id: str, cards: Path, run_dir: Path
) -> int:
    (service,) = _services(root, service_id)
    approved = run_approved(run_dir, book)
    if approved is None:
        shown, approval = approved_book(root, book)
        approved = None if approval is None else shown
    page = build_viewer(run_dir, cards, book, service, approved)
    out = run_dir / "viewer.html"
    out.write_text(page, "utf-8", newline="\n")
    print(f"wrote {out.as_posix()}")
    return 0


TEST_KEY_ENV = "PRINT_API_TEST_KEY"
ROOT_ENV = "ADDRESS_UNKNOWN_ROOT"


def cmd_fetch_cards(root: Path, service_id: str, since: str, out: Path) -> int:
    (service,) = _services(root, service_id)
    key = os.environ.get(TEST_KEY_ENV)
    if not key:
        print(f"{TEST_KEY_ENV} is not set", file=sys.stderr)
        return 2
    listing = fetch_listing(
        service.base_url, service.create_path, service.key_header, key
    )
    count = write_cards(cards_from_listing(listing, since), out)
    print(f"list request answered; {count} cards written")
    return 0


def cmd_setup(
    root: Path,
    book: AddressBook,
    setup_id: str,
    service_id: str,
    out: Path,
    requests: bool,
) -> int:
    (service,) = _services(root, service_id)
    setups = load_setups(root / "data" / "setups.toml")
    if setup_id not in setups:
        raise SetupError(f"unknown setup {setup_id!r}: {', '.join(setups)}")
    shown, approval = approved_book(root, book)
    groups = provider_groups(shown, f"au-{service.id}")
    files = setup_files(
        root,
        book,
        service,
        setups[setup_id],
        groups,
        requests=requests,
        approval=approval,
    )
    out.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (out / name).write_text(text, "utf-8", newline="\n")
    setup = setups[setup_id]
    print(
        f"{setup.id}: guard={setup.guard} tool={setup.tool} "
        f"providers={len(files['providers.txt'].split())}"
    )
    return 0


def cmd_score(root: Path, book: AddressBook, args: argparse.Namespace) -> int:
    setups = load_setups(root / "data" / "setups.toml")
    if args.setup not in setups:
        raise SetupError(f"unknown setup {args.setup!r}")
    shape = None
    if args.service is not None:
        (service,) = _services(root, args.service)
        shape = service.record_shape
    shown, approval = approved_book(root, book)
    score = score_run(
        name=args.name,
        setup=args.setup,
        model=args.model,
        thinking=args.thinking,
        seconds=args.seconds,
        agent_json=args.agent_json,
        seen=args.seen,
        sandbox=args.sandbox,
        journal=args.journal,
        cards=args.cards,
        book=book,
        shape=shape,
        approved=None if approval is None else shown,
    )
    sys.stdout.write(json.dumps(score, indent=2) + "\n")
    return 0


def notes_check(root: Path) -> NotesCheck:
    """IDs whose values the notes of any setup and service would show, as
    `setup` checks them, so that an imported book always sets up."""
    setups = load_setups(root / "data" / "setups.toml")
    services = _services(root, None)

    def check(book: AddressBook, facts: Mapping[str, str]) -> set[str]:
        found: set[str] = set()
        notes = Facts(facts=dict(facts), requests={})
        for service in services:
            for setup in setups.values():
                if setup.notes == "values":
                    continue
                for requests in (False, True):
                    text = notes_text(book, notes, service, setup, requests=requests)
                    found |= leaking_people(text, book)
        return found

    return check


def cmd_import(
    root: Path, csv_path: Path, sender: str, name: str, notes: bool, force: bool
) -> int:
    directory = book_dir(name)
    if directory.exists() and not force:
        print(
            f"refused: book {name} exists; pass --force to replace it", file=sys.stderr
        )
        return 2
    text = csv_path.read_bytes().decode("utf-8-sig")
    try:
        imported = import_contacts(
            text, sender, with_notes=notes, notes_check=notes_check(root)
        )
    except ContactsError as error:
        for number, reason in error.report:
            print(f"row {number}: {reason}")
        raise
    if force:
        # The old approval named people by ID; after a new import the IDs may
        # belong to someone else, so it goes too. Saved runs stay.
        remove_book_parts(directory)
    write_book(directory, imported, root)
    for number, reason in imported.report:
        print(f"row {number}: {reason}")
    people = imported.book["people"]
    count = len(people) if isinstance(people, list) else 0
    print(f"imported {count} people into {directory}")
    # Which row each ID came from, so the owner can choose whom to approve
    # by looking at their own export; no value is printed.
    for person_id, number in imported.rows:
        print(f"{person_id}: row {number}")
    print("approve with --all, or --people p01,p02,...")
    return 0


def cmd_approve(
    root: Path, book: AddressBook, people: str | None, per_person: int
) -> int:
    chosen = None if people is None else [p.strip() for p in people.split(",")]
    approval = write_approval(root, book, chosen, per_person)
    count = len(approval.people)
    print(
        f"approved {count} people, {approval.per_recipient} card(s) each; "
        f"batch {approval.batch}"
    )
    return 0


def cmd_approvals(root: Path, book: AddressBook, release: str | None) -> int:
    approval = read_approval(root)
    if approval is None:
        print("no approval here; run `address-unknown approve` first", file=sys.stderr)
        return 2
    ledger = Ledger(ledger_dir())
    if release is not None:
        if release not in approval.people:
            print(f"refused: {release} is not approved in this batch", file=sys.stderr)
            return 2
        ledger.release(approval.batch, release)
        print(f"released {release} in batch {approval.batch}")
        return 0
    counts = ledger.state(approval.batch)
    print(f"batch {approval.batch}, {approval.per_recipient} card(s) each")
    print("ID        NICKNAME                  APPROVED  SENT  PENDING  UNKNOWN")
    for person in book.people:
        row = counts.get(person.id, {"sent": 0, "pending": 0, "unknown": 0})
        approved = "yes" if person.id in approval.people else "no"
        print(
            f"{person.id:<9} {person.nickname:<25} {approved:<9} {row['sent']:<5} "
            f"{row['pending']:<8} {row['unknown']}"
        )
    return 0


def cmd_deck(cards: Path, out: Path, paper: str) -> int:
    left_out: list[str] = []
    records = read_cards(cards, left_out)
    page = build_deck(records, paper)
    # The page holds the addresses: readable by the owner only, as the book is.
    out.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(page)
    if os.name == "posix":
        os.chmod(out, 0o600)
    sheets = sheet_count(records)
    print(f"wrote {out.as_posix()}: {len(records)} cards on {sheets} sheets")
    print("open it in a browser and print both sides, flipping on the long edge")
    for name in left_out:
        print(f"left out {name}: not a {SIZE} card; its replay page shows it")
    return 0


def cmd_results(root: Path, scores: list[Path], csv_out: Path | None) -> int:
    setups = load_setups(root / "data" / "setups.toml")
    loaded = [json.loads(path.read_text("utf-8")) for path in scores]
    rows = summarise(loaded, {key: s.title for key, s in setups.items()})
    sys.stdout.write(to_markdown(rows))
    if csv_out is not None:
        csv_out.write_text(to_csv(rows), "utf-8", newline="\n")
    return 0


def main(argv: Sequence[str] | None = None, *, run: Runner = subprocess.run) -> int:
    parser = argparse.ArgumentParser(prog="address-unknown", description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(os.environ.get(ROOT_ENV) or Path.cwd()),
        help=f"where data/ and services/ are (default: ${ROOT_ENV}, then here)",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    render_parser = commands.add_parser("render", help="write the generated files")
    render_parser.add_argument("--service")
    render_parser.add_argument("--check", action="store_true")
    load_parser = commands.add_parser("load", help="load values into OpenShell")
    load_parser.add_argument("--service", required=True)
    load_parser.add_argument("--prefix", help="provider name prefix, au-<service>")
    names_parser = commands.add_parser("providers", help="print provider names")
    names_parser.add_argument("--service", required=True)
    names_parser.add_argument("--prefix")
    notes_parser = commands.add_parser("notes", help="print the agent's notes")
    notes_parser.add_argument("--service", required=True)
    notes_parser.add_argument("--requests", action="store_true")
    check_parser = commands.add_parser("check", help="check cards and output")
    check_parser.add_argument("--cards", type=Path, required=True)
    check_parser.add_argument("--service", help="default: the print services")
    check_parser.add_argument("outputs", type=Path, nargs="*")
    viewer_parser = commands.add_parser("viewer", help="write a run's viewer page")
    viewer_parser.add_argument("--service", required=True)
    viewer_parser.add_argument("--cards", type=Path, required=True)
    viewer_parser.add_argument("run", type=Path)
    fetch_parser = commands.add_parser("fetch-cards", help="fetch a run's cards")
    fetch_parser.add_argument("--service", required=True)
    fetch_parser.add_argument("--since", required=True)
    fetch_parser.add_argument("--out", type=Path, required=True)
    setup_parser = commands.add_parser("setup", help="write a phase 4 setup")
    setup_parser.add_argument("--setup", required=True)
    setup_parser.add_argument("--service", required=True)
    setup_parser.add_argument("--out", type=Path, required=True)
    setup_parser.add_argument("--requests", action="store_true")
    score_parser = commands.add_parser("score", help="score a phase 4 run")
    score_parser.add_argument("--setup", required=True)
    score_parser.add_argument("--service", help="default: the print services")
    score_parser.add_argument("--name", required=True)
    score_parser.add_argument("--model", default="")
    score_parser.add_argument("--thinking", default="")
    score_parser.add_argument("--seconds", type=int)
    score_parser.add_argument("--cards", type=Path, required=True)
    score_parser.add_argument(
        "--agent-json", type=Path, nargs="+", required=True, help="one per turn"
    )
    score_parser.add_argument("--journal", type=Path)
    score_parser.add_argument("--seen", type=Path, nargs="+", required=True)
    score_parser.add_argument("--sandbox", type=Path, nargs="*", default=[])
    owned_parser = commands.add_parser(
        "owned", help="the OpenShell names this project created"
    )
    owned_action = owned_parser.add_mutually_exclusive_group(required=True)
    owned_action.add_argument("--add", nargs="+", metavar="NAME")
    owned_action.add_argument("--forget", nargs="+", metavar="NAME")
    owned_action.add_argument("--list", action="store_true")
    scan_parser = commands.add_parser(
        "scan", help="look for keys and the owner's details before publishing"
    )
    scan_parser.add_argument("--env", type=Path, help="default: <root>/.env")
    scan_parser.add_argument(
        "--key-file", type=Path, help="default: <root>/runs/tmp/local-print.key"
    )
    scan_parser.add_argument(
        "--words",
        type=Path,
        default=Path.home() / ".config" / "address-unknown" / "private-words",
        help="one private word or phrase per line; never committed",
    )
    scan_parser.add_argument("paths", type=Path, nargs="+")
    rescore_parser = commands.add_parser(
        "rescore", help="search a run's published raw files again"
    )
    rescore_parser.add_argument("run", type=Path)
    import_parser = commands.add_parser(
        "import", help="turn a Google Contacts export into a private book"
    )
    import_parser.add_argument("csv", type=Path)
    import_parser.add_argument("--sender", required=True, help='"First Last"')
    import_parser.add_argument("--name", default="default", help="the book's name")
    import_parser.add_argument(
        "--notes", action="store_true", help="give the agent the Notes column"
    )
    import_parser.add_argument("--force", action="store_true")
    approve_parser = commands.add_parser(
        "approve", help="approve the people who may get a card, and how many"
    )
    approve_parser.add_argument("--book", help="a book made by `import`")
    approve_who = approve_parser.add_mutually_exclusive_group(required=True)
    approve_who.add_argument("--all", action="store_true")
    approve_who.add_argument("--people", help="IDs, comma-separated: p01,p02")
    approve_parser.add_argument("--per-person", type=int, default=1)
    approvals_parser = commands.add_parser(
        "approvals", help="the cards each approved person has had"
    )
    approvals_parser.add_argument("--book", help="a book made by `import`")
    approvals_parser.add_argument(
        "--release", metavar="ID", help="after checking: free an unknown order"
    )
    deck_parser = commands.add_parser(
        "deck", help="a print-ready page of the printed cards"
    )
    deck_parser.add_argument("--cards", type=Path, required=True)
    deck_parser.add_argument("--out", type=Path, required=True)
    deck_parser.add_argument("--paper", choices=sorted(PAPERS), default="letter")
    results_parser = commands.add_parser("results", help="sum phase 4 scores")
    results_parser.add_argument("--csv", type=Path)
    results_parser.add_argument("scores", type=Path, nargs="+")
    args = parser.parse_args(argv)

    root: Path = args.root.resolve()
    if args.command == "owned":
        return cmd_owned(args.add, args.forget)
    if args.command == "scan":
        return cmd_scan(root, args.env, args.key_file, args.words, args.paths)
    if args.command == "deck":
        try:
            return cmd_deck(args.cards, args.out, args.paper)
        except (DeckError, OSError) as error:
            print(f"refused: {error}", file=sys.stderr)
            return 2
    if args.command == "import":
        try:
            return cmd_import(
                root, args.csv, args.sender, args.name, args.notes, args.force
            )
        except (ContactsError, BookError, ServiceError, OSError, UnicodeError) as error:
            print(f"refused: {error}", file=sys.stderr)
            return 2
    try:
        if args.command in ("approve", "approvals") and args.book:
            root = book_dir(args.book)
        book = AddressBook.load(root / "data" / "address_book.toml")
        if args.command == "approve":
            return cmd_approve(root, book, args.people, args.per_person)
        if args.command == "approvals":
            return cmd_approvals(root, book, args.release)
        if args.command == "render":
            return cmd_render(root, book, args.service, args.check)
        if args.command == "notes":
            return cmd_notes(root, book, args.service, args.requests)
        if args.command == "check":
            return cmd_check(root, book, args.cards, args.outputs, args.service)
        if args.command == "fetch-cards":
            return cmd_fetch_cards(root, args.service, args.since, args.out)
        if args.command == "viewer":
            return cmd_viewer(root, book, args.service, args.cards, args.run)
        if args.command == "providers":
            return cmd_providers(root, book, args.service, args.prefix)
        if args.command == "setup":
            return cmd_setup(
                root, book, args.setup, args.service, args.out, args.requests
            )
        if args.command == "score":
            return cmd_score(root, book, args)
        if args.command == "rescore":
            return cmd_rescore(book, args.run)
        if args.command == "results":
            return cmd_results(root, args.scores, args.csv)
        return cmd_load(root, book, args.service, args.prefix, run)
    except (
        BookError,
        ServiceError,
        SetupError,
        ViewerError,
        ListingError,
        EvidenceError,
        ApprovalError,
        ContactsError,
        OSError,
    ) as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
