# Phase 2: Boundary

**When:** 19 December. No agent yet.

- [ ] Set up the Python project with `uv`, `ruff` and `pytest`.
- [ ] Address book: 12 fictional people and a command that loads them into OpenShell providers.
- [ ] Middleware, request side: labels only in the recipient and sender block, one person per order, right field.
- [ ] Middleware, reply side: field allowlist, reduced error replies.
- [ ] Configuration per service: host, recipient fields, reply allowlist.
- [ ] Local print service that echoes the full address in changed form and renders a card.
- [ ] Final policy: create and status paths only.
- [ ] Tests for every rule, with one allowed and one refused case each. Include unreadable bodies and a stopped middleware.

**Done when:** a plain script prints 12 correct cards, its captured output contains no address, and all tests pass.
