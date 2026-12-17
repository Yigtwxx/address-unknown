# Phase 2: Boundary

**When:** 19 December. No agent yet.

- [ ] Set up the Python project with `uv`, `ruff` and `pytest`.
- [ ] Address book: 12 fictional people, a fictional sender and a command that loads them into OpenShell providers.
- [ ] Middleware, request side: only one person's labels in the recipient block, only the owner's in the sender block, each in the right field, and no labels anywhere else.
- [ ] Middleware, reply side: field allowlist, reduced error replies.
- [ ] Configuration per service: host, recipient and sender fields, reply allowlist.
- [ ] Local print service that echoes the full address in changed form and renders a card.
- [ ] Final policy: create and status paths only.
- [ ] Tests for every rule, with one allowed and one refused case each. Include unreadable bodies and a stopped middleware.

**Done when:** a plain script prints 12 correct cards, its captured output contains no address, and all tests pass.
