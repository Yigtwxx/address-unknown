"""Draw the README's picture and the example deck from one run's cards.

    uv run python scripts/figures.py --cards runs/tmp/video-1/cards --out docs/media

Writes before-after.png (one person's order as the agent sent it, beside the
card that was printed) and example-deck.pdf (the run's cards laid out for a
home printer, Letter). Uses the repository's book and the local print
service's configuration. Needs Chrome, Chromium or Edge; pass --browser when
none is found. The pages are written to a temporary folder and removed.

The committed pictures come from run video-1, whose cards stay on the host in
runs/tmp/video-1/cards (Git ignores runs/tmp). Any run's cards work.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from address_unknown.book import AddressBook
from address_unknown.deck import build_deck, read_cards
from address_unknown.figure import before_after, card_for
from address_unknown.service import ServiceConfig

ROOT = Path(__file__).resolve().parent.parent
BROWSERS = (
    "chrome",
    "google-chrome",
    "chromium",
    "chromium-browser",
    "msedge",
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
    "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
)


def find_browser(given: str | None) -> str:
    for name in (given,) if given else BROWSERS:
        found = shutil.which(name) or (name if Path(name).is_file() else None)
        if found:
            return found
    raise SystemExit("no Chrome, Chromium or Edge found; pass --browser PATH")


def headless(browser: str, profile: Path, page: Path, *options: str) -> None:
    command = [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--hide-scrollbars",
        f"--user-data-dir={profile}",
        *options,
        page.resolve().as_uri(),
    ]
    subprocess.run(command, check=True, capture_output=True, timeout=120)


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--cards", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "media")
    parser.add_argument("--person", default="grandma")
    parser.add_argument("--browser")
    args = parser.parse_args()

    book = AddressBook.load(ROOT / "data" / "address_book.toml")
    service = ServiceConfig.load(ROOT / "services" / "local-print.toml")
    entry = next((p for p in book.people if p.id == args.person), None)
    if entry is None:
        raise SystemExit(f"{args.person} is not in the book")
    records = read_cards(args.cards)
    browser = find_browser(args.browser)
    args.out.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="au-figures-") as folder:
        work = Path(folder)
        picture = work / "before-after.html"
        picture.write_text(
            before_after(card_for(records, entry, service), entry, book, service),
            "utf-8",
        )
        deck = work / "deck.html"
        deck.write_text(build_deck(records, "letter"), "utf-8")
        headless(
            browser,
            work / "profile",
            picture,
            "--force-device-scale-factor=2",
            "--window-size=1200,600",
            f"--screenshot={(args.out / 'before-after.png').resolve()}",
        )
        headless(
            browser,
            work / "profile",
            deck,
            "--no-pdf-header-footer",
            f"--print-to-pdf={(args.out / 'example-deck.pdf').resolve()}",
        )
    print(f"wrote {args.out.as_posix()}/before-after.png and example-deck.pdf")
    return 0


if __name__ == "__main__":
    sys.exit(main())
