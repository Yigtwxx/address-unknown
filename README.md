# Address Unknown

**Everyone hides API keys from their agent. I hid my grandmother.**

Address Unknown is an [OpenClaw](https://github.com/openclaw/openclaw) assistant that sends a Christmas card to everyone on your list without learning where anyone lives. It writes the messages, places the print orders and reports back. The street addresses stay outside its sandbox, held by [NVIDIA OpenShell](https://github.com/ai-openshell/openshell).

> **Status: in development.** The OpenClaw agent now writes its own script in the sandbox and mails the cards: seven full runs, six through a local print service and one through PostGrid's test mode, each printed 12 of 12 correct cards, and no address value turned up on the agent's side ([phase 3](docs/plan/phase-3-agent.md)). The measurements below are not done yet. See the [plan](docs/plan/README.md).

## The problem

Sending cards is a chore worth handing over. Handing it over means giving a dozen home addresses to an agent, to every skill it runs and to the company that hosts its model. The people on the list never agreed to that.

Telling the model to keep the addresses private is a request. Keeping them out of its reach is a boundary.

## How it will work

```mermaid
flowchart LR
    A["OpenClaw agent<br/>sees $GRANDMA_LINE1"] --> B["Request check<br/>right person, right field"]
    B --> C["OpenShell<br/>fills in the real address"]
    C --> D["Print service"]
    D --> E["Reply filter<br/>drops everything personal"]
    E --> A
```

1. The owner loads names and addresses into OpenShell on the host. The sandbox only receives labels such as `GRANDMA_LINE1`.
2. The agent reads the print service's API documentation and writes its own script. There is no ready-made "send card" tool.
3. Custom OpenShell middleware checks each order. The recipient block takes one listed person's labels and the sender block takes the owner's. A label anywhere else is refused, and so is plain text in either block.
4. OpenShell replaces the labels with real values on the way to the print service, and nowhere else.
5. The same middleware reduces the reply to a few allowed fields, because print services send the full address back.

The [design](docs/design.md) has the details. The [threat model](docs/threat-model.md) lists what this does not protect.

## Why not a small `send_card(person)` tool?

For one service, that works, and it is a fair alternative. It covers only the calls that go through it, and someone has to write one for each service. Here the agent may write any script or run any skill, and the same boundary applies to all of them. We will measure both approaches and publish the result either way.

Adding a service should need only configuration. That is not tested yet, and the second service is the first thing to be cut if time runs out.

## Results

Not measured yet. This is what will be reported, for 12 fictional people:

| Setup | Addresses found in what the agent saw | Cards printed correctly |
| --- | --- | --- |
| No boundary | pending | pending |
| Labels only | pending | pending |
| Labels and middleware | pending | pending |
| Host-side `send_card` tool | pending | pending |

## Documentation

- [Design](docs/design.md)
- [Threat model](docs/threat-model.md)
- [Plan and phases](docs/plan/README.md)
- [Contributing](CONTRIBUTING.md) and [security reports](SECURITY.md)

## About this project

Built for the [OpenClaw Challenge: Round 2](https://dev.to/challenges/openclaw-2026-12-16) on DEV. All people and addresses in this repository are fictional.

Research, planning and documentation so far were done with Claude Code, with a second opinion from OpenAI Codex. The full list of models and third-party code will be completed before submission.

Not affiliated with or endorsed by NVIDIA, OpenClaw or any print service.

## License

[Apache License 2.0](LICENSE)
