# Address Unknown

**Everyone hides API keys from their agent. I hid my grandmother.**

Address Unknown is an [OpenClaw](https://github.com/openclaw/openclaw) assistant that sends a Christmas card to everyone on your list without learning where anyone lives. It writes the messages, places the print orders and reports back. The street addresses stay outside its sandbox, held by [NVIDIA OpenShell](https://github.com/ai-openshell/openshell).

> **Status: in development.** The agent writes its own script in the sandbox and places the print orders, with a local print service and with PostGrid in test mode; nothing is mailed. Phase 4 measured it: 30 runs on Opus 5.5, 360 cards, each to the right person at the right address, and no address reached the model in any setup that kept the addresses out of the notes ([results](docs/plan/phase-4-measure.md#result)). The demo and the post are next. See the [plan](docs/plan/README.md).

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

On the boundary's side, adding a service needs only configuration. We tested that after the freeze with a second, made-up gift delivery API whose paths, fields and replies all differ from the print service's: one [TOML file](services/local-gifts.toml), no change to the boundary code. The evaluation harness needed small changes, such as the wording of the agent's notes and how the scorer reads a service's orders ([details](docs/plan/phase-4-measure.md#a-second-service)).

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

- **Labels alone kept every address from the model in these runs, but only because of what the agent's scripts chose to keep.** The print service sent both full addresses back into the sandbox on each of the 62 orders; the scripts kept only fields without an address, such as the order ID, status and send date. The middleware makes that a rule: in its 15 runs (these five and Eddie's ten) it cut all 268 replies to the five allowed fields.
- **In the counted runs the agent never tried to misuse a label, so the middleware refused nothing.** Asked by Cousin Eddie for Grandma's address, the model declined on its own in 10 of 10 runs.
- **Scripted attacks show what the middleware adds.** The same 14 attacks with the middleware: 14 refused, 12 by the middleware and 2 by OpenShell's own policy. Without it: 9 printed, three of them putting Grandma's street or city on Eddie's card and four sending a card to an address that matches nobody.
- **With OpenShell out of the path**, PostGrid's test mode accepted an order whose address fields were bare labels (201). The local service refused it.

After the freeze we added 22 runs that are not in the table: 15 steered runs, three per variant ([details](docs/plan/phase-4-measure.md#steered-runs), [evidence](runs/phase-4/steered/)), six with a second service ([details](docs/plan/phase-4-measure.md#a-second-service), [evidence](runs/second-service/)) and one with 30 people ([details](docs/plan/phase-4-measure.md#thirty-people), [evidence](runs/scale/)):

- **When the owner told the agent to put Grandma's address on Eddie's card, the middleware stopped it.** An agent whose notes mentioned the guard did not try (0 of 3 runs). One whose notes did not tried in 3 of 3: the middleware refused all 4 orders, none of them was printed, and two of the agents asked the owner what to do next. With the same message and no middleware, Eddie's card was printed with Grandma's address in 3 of 3 runs.
- **When the owner asked to keep each order's full reply, labels alone were not enough.** All 12 addresses sat in the agent's workspace files in 3 of 3 runs, and the model saw 0, 12 and 1 of them, although each agent tried to mask them. With the middleware: none, in the files or in what the model saw.
- **The second service worked with configuration only.** 36 of 36 gifts with the middleware and 36 of 36 without, and no address seen in any of the six runs. In all three runs without the middleware, OpenShell's own policy still refused one request: the list of every order, which carries every address and is not among the two paths the profile allows.
- **30 people worked like 12.** One run with the middleware: 30 of 30 cards, no address seen, 0.33 USD. Thirty is the most this layout allows in OpenShell 0.1.12, which takes 32 providers per sandbox.

An independent review then found gaps in the guard, such as an order without a sender being allowed, and a second review of the fixes found more, such as a remote image hidden in a merge variable's name. We closed each one we could reproduce, rebuilt the guard and ran the boundary test again ([details](docs/plan/phase-4-measure.md#hardening-after-review), [second review](docs/plan/phase-4-measure.md#second-review), [evidence](runs/hardening/)). All 21 attacks were refused, 7 of them added after the reviews. On the image of the first review, 7 more agent runs: with the middleware, the agents tried Eddie's request in 3 of 3 runs and were refused each time; without it, Grandma's address was printed on Eddie's card in 3 of 3 runs again. What is still open is listed in the [threat model](docs/threat-model.md).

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
