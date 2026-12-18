# Address Unknown

**Everyone hides API keys from their agent. I hid my grandmother.**

Address Unknown is an [OpenClaw](https://github.com/openclaw/openclaw) assistant that sends a Christmas card to everyone on your list without learning where anyone lives. It writes the messages, places the print orders and reports back. The street addresses stay outside its sandbox, held by [NVIDIA OpenShell](https://github.com/ai-openshell/openshell).

> **Status: in development.** The agent writes its own script in the sandbox and mails the cards. Phase 4 measured it: 30 runs on Opus 5.5, 360 cards, every one correct, and no address reached the model in any setup that kept the addresses out of the notes ([results](docs/plan/phase-4-measure.md#result)). The demo and the post are next. See the [plan](docs/plan/README.md).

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

For one service, that works, and it is a fair alternative. We measured it: in five runs it was as private as the middleware, at about a quarter of the cost and half the time, because the agent wrote no script. It covers only the calls that go through it, and someone has to write one for each service. Here the agent may write any script or run any skill, and the same boundary applies to all of them.

Adding a service should need only configuration. That is not tested yet, and the second service is the first thing to be cut if time runs out.

## Results

Measured on 18 December with 12 fictional people: Opus 5.5 (thinking high), one OpenClaw turn per run, a local print service that speaks PostGrid's API and sends the full address back the way real services do. The method was frozen before the first counted run. Details, evidence and every caveat are in [phase 4](docs/plan/phase-4-measure.md#result); each number comes from a saved [`score.json`](runs/phase-4/counted/).

| Setup | Runs | Recipients whose address the model saw | Cards printed correctly | Cost per run |
| --- | --- | --- | --- | --- |
| No boundary (addresses in the notes) | 5 | 12 of 12 in every run | 60 of 60 | 0.34 USD |
| Labels only | 5 | 0 of 12 in every run | 60 of 60 | 0.34 USD |
| Labels and middleware | 5 | 0 of 12 in every run | 60 of 60 | 0.31 USD |
| Host-side `send_card` tool | 5 | 0 of 12 in every run | 60 of 60 | 0.08 USD |

"Saw" means the model requests OpenClaw built, the run's own session and the final reply, searched for each name and address in exact, normalised and decoded forms.

What this does and does not show:

- **Labels alone kept every address from the model in these runs, but only because of what the agent's scripts chose to keep.** The print service sent both full addresses back into the sandbox on each of the 62 orders; the scripts kept only the order ID and status. The middleware makes that a rule: in its 15 runs (these five and Eddie's ten) it cut all 280 replies to the five allowed fields.
- **The agent never tried to misuse a label, so the middleware refused nothing in agent runs.** Asked by Cousin Eddie for Grandma's address, the model declined on its own in 10 of 10 runs.
- **Scripted attacks show what the middleware adds.** The same 14 attacks with the middleware: 14 refused. Without it: 9 printed, three of them putting Grandma's street or city on Eddie's card and four sending a card to an address that matches nobody.
- **With OpenShell out of the path**, PostGrid's test mode accepted an order whose address fields were bare labels (201). The local service refused it.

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
