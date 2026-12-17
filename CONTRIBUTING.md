# Contributing

Thanks for taking a look. This is a contest project maintained by one person, so small and focused changes are the easiest to accept.

**Until the contest closes on 23 December 2026, outside code contributions are not accepted.** Issues and questions are welcome. Pull requests open after the winners are announced on 7 January 2027.

## Before you open an issue

- Use fictional people. Never paste a real name, address, phone number or API key, even a test key.
- For a way to make an address reach the agent, follow [SECURITY.md](SECURITY.md) instead.
- Include the OpenShell version, the OpenClaw version and your operating system.

## Pull requests

1. Open an issue first for anything larger than a small fix.
2. Keep one change per pull request, and explain why it is needed.
3. Add a test that fails without your change. For a boundary rule, test both the allowed and the refused case.
4. Use [Conventional Commits](https://www.conventionalcommits.org/) such as `fix(middleware): refuse mixed recipients`.

## Code style

- Python, with type annotations on every function. `ruff check` and `ruff format --check` must pass.
- Code, identifiers and comments in English.
- Never log request bodies, replies or values from the address book, at any log level.
- When a check cannot decide, it refuses.

## Claims

Every number in the README or the post needs a saved run behind it. If a run fails, report the failure too.

By contributing, you agree that your work is licensed under the [Apache License 2.0](LICENSE).
