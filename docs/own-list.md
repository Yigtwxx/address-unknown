# Your own list

Your Google Contacts become a private book, you approve who gets a card and how many, and the agent sends them. Inside WSL, after `scripts/setup.sh`:

```bash
uv run address-unknown import /mnt/c/Users/YOU/Downloads/contacts.csv --sender "First Last" --name family
uv run address-unknown approve --book family --all --per-person 1
bash scripts/agent_run.sh christmas --book family
uv run address-unknown approvals --book family
```

- **`import`** reads a Google Contacts export ("Google CSV", the current or the older column names). It reads only names, nicknames, addresses and, with `--notes`, the Notes column. The sender is the row whose first and last name match `--sender`. People get IDs `p01`, `p02` and so on, so no label carries a name. The report names row numbers and reason codes (below), never a value, and ends with the export row each ID came from (`p01: row 3`), so you can choose whom to approve from your own file. `--force` replaces a book and its approval and keeps its runs.
  Without `--notes` the agent has only nicknames to write from. If your shell does not find `uv`, run the `export PATH=…` line `setup.sh` printed at the end.
- **`approve`** names the people who may get a card (`--all` or `--people p01,p03`) and how many each (`--per-person`). Only approved people get labels and notes, and the guard refuses any card beyond the approval. Approving again starts a new batch.
- **`agent_run.sh --book`** runs the agent against the book. The run, its cards, its replay page and `deck.html` go to the book's `runs/`, not to the repository's.
- **`approvals`** shows the cards sent, pending and unknown for each person. An order whose reply never came stays pending, and one with a 5xx reply counts as unknown. Each still counts as used, because the card may have been printed. If you know it was not, `--release p03` frees that person's pending and unknown cards.

Where things are kept: the book under `~/.local/share/address-unknown/books/NAME/` (folders 700, files 600; `ADDRESS_UNKNOWN_BOOKS` moves it), and the guard's ledger under `~/.local/state/address-unknown/ledger/`, one file per batch. Limits: United States addresses only, and at most 30 people (OpenShell 0.1.12 takes 32 providers per sandbox).

## Printing the cards yourself

The local print service only pretends to print. To send the cards for real, print them at home: each run writes `<book>/runs/NAME/tmp/deck.html`, and `deck` lays out any folder of printed cards:

```bash
uv run address-unknown deck --cards <book>/runs/christmas/tmp/cards \
  --out <book>/runs/christmas/tmp/deck.html --paper a4
```

`<book>` is `~/.local/share/address-unknown/books/NAME`; the file is readable by you only, and Git ignores any `deck.html`. Open the page in a browser and print it at 100% (actual size), with no margins, background graphics on, on both sides and flipping on the long edge. Print one sheet first: its front and back must carry the same "sheet 1 of N". With a one-sided printer, print the odd pages, put the stack back in and print the even pages; if the backs come out in the wrong order, print the even pages in reverse. Each sheet holds two 6×4 cards with crop marks (the size every saved run chose; `deck` leaves out a card of another size and names its file); the back has a box for a stamp in place of the test print's. "Save as PDF" as the printer gives a file ([example](media/example-deck.pdf)). The page holds the addresses, so keep it with the book.

## What the report means

The whole file is refused:

| Code | Meaning |
| --- | --- |
| `header_unrecognised` | Not a Google Contacts export. It needs first and last name columns and the first address's street, city, region and postal code. |
| `sender_not_found`, `sender_ambiguous` | No row, or more than one, has the `--sender` name. |
| `sender_unusable` | The sender's row has no usable United States address, or the notes' own text would show one of its values. |
| `no_recipients` | No row is left. The rows printed before it say why each was skipped. |
| `too_many_recipients` | More than 30 rows can be used. Export one contact label instead. |
| `bad_book_name` | `--name` may hold letters, digits, `-` and `_`, up to 40 characters. |

A row is skipped:

| Code | Meaning |
| --- | --- |
| `missing_field` | No first or last name, street, city, state or five-digit ZIP, or a value with characters the book does not take. |
| `ambiguous_address` | Several addresses and none, or more than one, labelled Home. Label one Home. |
| `unsupported_country` | The country is not the United States (written as US, USA, U.S., U.S.A., United States or United States of America, or left empty). |
| `unsupported_region` | Not a US state or its two-letter code. |
| `name_collides` | The name the agent would see holds a value from the list, such as a first name that is another person's last name or city. Give the person a nickname that holds none. |
| `value_in_notes` | The notes' own text would show one of the row's values: a short last name such as Li is part of "list". The search counts any match, so the row cannot be used. |

A row is kept, with a change:

| Code | Meaning |
| --- | --- |
| `zip_shortened` | A ZIP+4 code was cut to its five digits. |
| `nickname_replaced` | The nickname held a value from the list, or text the book does not take, so the first name is used. |
| `note_dropped` | The note held a value from the list, so it was left out. |
