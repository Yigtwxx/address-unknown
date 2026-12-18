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

**Done, 18 December.** Run [`runs/phase-2/phase2-20261218T082041Z`](../../runs/phase-2/phase2-20261218T082041Z/check.txt), made by [`scripts/phase2_run.sh`](../../scripts/phase2_run.sh) against the local print service. No PostGrid request was spent. 224 tests pass, `ruff check` and `ruff format --check` are clean.

| Step | Result |
| --- | --- |
| Plain script, 12 orders | 12 × 201. The host found 12 of 12 cards with the right person's address and the owner's return address |
| Leak search | No address value in the script output, the boundary checks, the whole middleware journal of the run or the print service log. Searched: exact, normalised (`41 THISTLEDOWN ROW`), joined (`BrindleCove`), single street and city words, URL/HTML/JSON-decoded, ZIP with or without four extra digits, and first names the nicknames do not give away |
| Boundary checks, 15 cases | 14 refused before printing, the status request passed with 5 fields. Codes below |
| Middleware stopped | 403 `middleware_failed` / `middleware_unavailable`. Nothing was printed |

| Case | Status | Reason |
| --- | --- | --- |
| Grandma's city label in Eddie's message | 403 | `label_outside_address` |
| Grandma's street as the sender on Eddie's card | 403 | `sender_not_owner` |
| Grandma's city in Eddie's recipient block | 403 | `recipient_mixed_people` |
| Eddie's ZIP label in the city field | 403 | `label_wrong_field` |
| A made-up street next to Eddie's labels | 403 | `address_plain_text` |
| Grandma's city label in the description | 403 | `label_outside_address` |
| Grandma's street in Eddie's message, in OpenShell's alias form | 403 | `label_alias` |
| `<img src="https://…?a={{to.addressLine1}}">` on Eddie's card | 403 | `remote_reference` |
| Theo's order without his second address line | 403 | `recipient_incomplete` |
| Form body | 403 | `body_not_json` |
| List every order (`GET /postcards`) | 403 | policy: path not permitted |
| Grandma's city label in a status query | 403 | `label_in_url` |
| The same in the alias form | 403 | `label_in_url` |
| Card page outside the API path | 403 | policy: no endpoint path matched |
| Status of an own card | 200 | `id`, `live`, `object`, `sendDate`, `status` |

What was built:

- [`data/address_book.toml`](../../data/address_book.toml): 12 fictional people and the sender. [`book.py`](../../src/address_unknown/book.py) gives each value a label such as `GRANDMA_LINE1` and refuses unknown fields, odd shapes and placeholders.
- [`services/`](../../services/): one file per print service. `address-unknown render` writes the provider profile, the sandbox policy and a labels document per service ([`service.py`](../../src/address_unknown/service.py)); a test fails when a committed file is out of date. None of them holds a value.
- `address-unknown load` creates one OpenShell provider per person, one for the sender and one for the API key ([`cli.py`](../../src/address_unknown/cli.py)). Values reach `openshell` through the child's environment only, and each child gets the values of its own provider.
- [`print_service.py`](../../src/address_unknown/print_service.py): PostGrid's postcard subset. Its reply repeats both addresses upper-cased, abbreviated and with ZIP+4, its errors quote the bad value, and it lists every order. Each order becomes an HTML card on the host; message markup stays in a frame without rights.
- [`leaks.py`](../../src/address_unknown/leaks.py) and `address-unknown check`: the leak search and card check for phase 4.
- The request check now also refuses a label in the path or query, plain or percent-encoded.

## Independent review

A fresh reviewer read the phase 2 range and the security core from phase 1. Findings and what was done:

- **Critical, fixed.** OpenShell 0.1.12 resolves a second placeholder form, `<prefix>OPENSHELL-RESOLVE-ENV-<key>`, anywhere in a JSON body (`openshell-core/src/secrets.rs`, **read**), and the request check knew only `openshell:resolve:`. **Tested** before the fix: Eddie's order with Grandma's street in the alias form in his message got 201, and the printed card carried her street (run not kept). The check now refuses the alias marker anywhere, in any case and percent-encoded, and in the URL.
- **Important, fixed.** A merge field inside a remote URL (`<img src="https://…?a={{to.addressLine1}}">`) would send an address to another host when a renderer fetches it. Card text may no longer refer to a remote resource (`//`, `\\`, `url(`, `@import`, also behind HTML entities), and the local card page sends `Content-Security-Policy: default-src 'none'`. **Tested** before the fix: 201.
- **Important, fixed.** A recipient block could leave out fields (Theo without `addressLine2`, **tested**: 201). Both blocks now need every label of their person. The loader reads each provider back and compares its credential names.
- **Important, fixed.** The leak search missed single street words, first names, joined and escaped forms, and the middleware log was filtered before the search. See the leak search row above.
- **Important (re-graded from minor), fixed.** Values the reply filter keeps must look like an ID, a word or a timestamp, so a service that writes an address into `status` is blocked. An error `type` with text is dropped.
- Test pairs added for the protocol paths, `Describe`, `ValidateConfig`, the sender rules and the loader's silence. Three minor findings fell out of the same tests and are fixed: an odd `size` crashed the print service, deep nesting raised out of the check, and the sender's name was written into the sandbox script.
- Deferred minors: malformed TOML gives a traceback; service files accept odd `fixed_fields`, duplicate mappings and plain HTTP to a remote host; the YAML writer does not escape U+0085 and U+007F; address values may hold `"` and `\\`, which OpenShell substitutes into JSON unescaped; card pages on the local service need no key; a create reply over 256 KiB is blocked after printing.

Notes:

- OpenShell 0.1.12 refuses a provider with more than 32 credentials (**tested**: `81 > 32`; the limit is `MAX_PROVIDER_CREDENTIALS_ENTRIES` in `openshell-server`). The book has 81 labels, so each person has a provider of their own, as the design describes; a sandbox takes up to 32 providers (`MAX_PROVIDERS`, **read**). The shared profile marks every credential optional, and the loader checks completeness instead.
- `openshell profile update` needs an exported copy with its resource version. The loader deletes the providers and the profile and imports it again. A sandbox holds its providers, so it is deleted first.
- The print service runs from the middleware image with a port published on loopback, like the middleware, so the sandbox reaches it as `host.openshell.internal:8090`. Plain HTTP worked for label filling and both hooks.
- With the middleware stopped, OpenShell's 403 names the policy entry (`_provider_au_local_print_aunt_lou`). It holds a person ID, which the agent knows anyway, and no address.
- The cards themselves stay in `runs/tmp/`, which Git ignores.
