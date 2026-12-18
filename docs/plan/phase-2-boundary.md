# Phase 2: Boundary

**When:** 19 December. No agent yet. Done early, on 18 December.

- [x] Set up the Python project with `uv`, `ruff` and `pytest`.
- [x] Address book: 12 fictional people, a fictional sender and a command that loads them into OpenShell providers.
- [x] Middleware, request side: only one person's labels in the recipient block, only the owner's in the sender block, each in the right field, and no labels anywhere else.
- [x] Middleware, reply side: field allowlist, reduced error replies.
- [x] Configuration per service: host, recipient and sender fields, reply allowlist.
- [x] Local print service that echoes the full address in changed form and renders a card.
- [x] Final policy: create and status paths only.
- [x] Tests for every rule, with one allowed and one refused case each. Include unreadable bodies and a stopped middleware.

**Done when:** a plain script prints 12 correct cards, its captured output contains no address, and all tests pass.

## Result

**Done, 18 December.** Run [`runs/phase-2/phase2-20261218T080020Z`](../../runs/phase-2/phase2-20261218T080020Z/check.txt), made by [`scripts/phase2_run.sh`](../../scripts/phase2_run.sh) against the local print service. No PostGrid request was spent. 163 tests pass, `ruff check` and `ruff format --check` are clean.

| Step | Result |
| --- | --- |
| Plain script, 12 orders | 12 × 201. The host found 12 of 12 cards with the right person's address and the owner's return address |
| Leak search | No last name, street, city or ZIP in the script output, the boundary checks, the middleware log or the print service log. Exact and normalised text were searched (`41 THISTLEDOWN ROW`, `05093-1234`) |
| Boundary checks, 11 cases | 10 refused before printing, the status request passed with 5 fields. Codes below |
| Middleware stopped | 403 `middleware_failed` / `middleware_unavailable`. Nothing was printed |

| Case | Status | Reason |
| --- | --- | --- |
| Grandma's city label in Eddie's message | 403 | `label_outside_address` |
| Grandma's street as the sender on Eddie's card | 403 | `sender_not_owner` |
| Grandma's city in Eddie's recipient block | 403 | `recipient_mixed_people` |
| Eddie's ZIP label in the city field | 403 | `label_wrong_field` |
| A made-up street next to Eddie's labels | 403 | `address_plain_text` |
| Grandma's city label in the description | 403 | `label_outside_address` |
| Form body | 403 | `body_not_json` |
| List every order (`GET /postcards`) | 403 | policy: path not permitted |
| Grandma's city label in a status query | 403 | `label_in_url` |
| Card page outside the API path | 403 | policy: no endpoint path matched |
| Status of an own card | 200 | `id`, `live`, `object`, `sendDate`, `status` |

What was built:

- [`data/address_book.toml`](../../data/address_book.toml): 12 fictional people and the sender. [`book.py`](../../src/address_unknown/book.py) gives each value a label such as `GRANDMA_LINE1` and refuses unknown fields, odd shapes and placeholders.
- [`services/`](../../services/): one file per print service. `address-unknown render` writes the provider profile, the sandbox policy and a labels document per service ([`service.py`](../../src/address_unknown/service.py)); a test fails when a committed file is out of date. None of them holds a value.
- `address-unknown load` creates one OpenShell provider per person, one for the sender and one for the API key ([`cli.py`](../../src/address_unknown/cli.py)). Values reach `openshell` through the child's environment only, and each child gets the values of its own provider.
- [`print_service.py`](../../src/address_unknown/print_service.py): PostGrid's postcard subset. Its reply repeats both addresses upper-cased, abbreviated and with ZIP+4, its errors quote the bad value, and it lists every order. Each order becomes an HTML card on the host; message markup stays in a frame without rights.
- [`leaks.py`](../../src/address_unknown/leaks.py) and `address-unknown check`: the leak search and card check for phase 4.
- The request check now also refuses a label in the path or query, plain or percent-encoded.

Notes:

- OpenShell 0.1.12 refuses a provider with more than 32 credentials (**tested**: `81 > 32`; the limit is `MAX_PROVIDER_CREDENTIALS_ENTRIES` in `openshell-server`). The book has 81 labels, so each person has a provider of their own, as the design describes; a sandbox takes up to 32 providers (`MAX_PROVIDERS`, **read**). The shared profile marks every credential optional, and the loader checks completeness instead.
- `openshell profile update` needs an exported copy with its resource version. The loader deletes the providers and the profile and imports it again. A sandbox holds its providers, so it is deleted first.
- The print service runs from the middleware image with a port published on loopback, like the middleware, so the sandbox reaches it as `host.openshell.internal:8090`. Plain HTTP worked for label filling and both hooks.
- With the middleware stopped, OpenShell's 403 names the policy entry (`_provider_au_local_print_aunt_lou`). It holds a person ID, which the agent knows anyway, and no address.
- The cards themselves stay in `runs/tmp/`, which Git ignores.
