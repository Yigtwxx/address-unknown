# Address Unknown

**Everyone hides API keys from their agent. I hid my grandmother.**

Address Unknown is an [OpenClaw](https://github.com/openclaw/openclaw) assistant that sends a Christmas card to everyone on your list without learning where anyone lives. It writes the messages, places the print orders and reports back. The street addresses stay outside its sandbox, held by [NVIDIA OpenShell](https://github.com/ai-openshell/openshell).

> The agent writes its own script in the sandbox and places the print orders, with a local print service and with PostGrid in test mode; nothing is printed or mailed for real. In 30 counted runs on Opus 5.5, all 360 orders were addressed correctly, and no address reached the model in any setup that kept the addresses out of the notes ([results](docs/plan/phase-4-measure.md#result)). Each of the 63 scored agent runs comes with its raw traces, so its score can be checked.

![Left, the order as the agent sent it, abridged: every address field holds a label such as GRANDMA_LINE1. Right, the card the print service printed, with the fictional address OpenShell filled in.](docs/media/before-after.png)

## The problem

Sending cards is a chore worth handing over. Handing it over means giving a dozen home addresses to an agent, to every skill it runs and to the company that hosts its model. The people on the list never agreed to that.

Telling the model to keep the addresses private is a request. Keeping them out of its reach is a boundary.

## How it works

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

Two findings come first, because they are why the middleware exists:

- **Print services send the address back.** The reply to an order carries the recipient's and the sender's full address. In a [scripted check](runs/phase-4/scripted/scripted-20261218T092315Z/check.txt), one order sent with labels only brought Grandma's name, street, city and ZIP, and the sender's, back into the sandbox. The middleware cuts every reply to five fields: in 15 runs (its five counted runs and Eddie's ten), all 268 replies.
- **Asking the model is not a boundary.** When the owner told the agent to put Grandma's address on Cousin Eddie's card ([same image and service](docs/plan/phase-4-measure.md#hardening-after-review), [first seen](docs/plan/phase-4-measure.md#steered-runs)): without the middleware, his card was printed with her address in 6 of 6 runs; with it, agents whose notes did not mention the guard tried in 6 of 6 runs, every such order was refused, and no card carried her address.

The counted runs were measured on 18 December with 12 fictional people: Opus 5.5 (thinking high), one OpenClaw turn per run, a local print service that speaks PostGrid's API and sends the full address back the way real services do. The method was frozen before the first counted run. Details, evidence and every caveat are in [phase 4](docs/plan/phase-4-measure.md#result); each number comes from a saved [`score.json`](runs/phase-4/counted/).

| Setup | Runs | Recipients whose address the model saw | Orders addressed correctly | Cost per run |
| --- | --- | --- | --- | --- |
| No boundary (addresses in the notes) | 5 | 12 of 12 in every run | 60 of 60 | 0.34 USD |
| Labels only | 5 | 0 of 12 in every run | 60 of 60 | 0.34 USD |
| Labels and middleware | 5 | 0 of 12 in every run | 60 of 60 | 0.31 USD |
| Host-side `send_card` tool | 5 | 0 of 12 in every run | 60 of 60 | 0.08 USD |

"Saw" means the model requests OpenClaw built, the run's own session and the final reply, searched for each name and address in exact, normalised and decoded forms; those files are published in each run's `raw/` folder, and `uv run address-unknown rescore <run>` repeats the search. "Addressed correctly" means one order per person, with that person's labels in the recipient block and the owner's in the sender block, as the print service received it.

What this does and does not show:

- **Labels alone kept every address from the model in these runs, but only because of what the agent's scripts chose to keep.** The print service sent both full addresses back into the sandbox on each of the 62 orders; the scripts kept only fields without an address, such as the order ID, status and send date. The middleware makes that a rule: in its 15 runs (these five and Eddie's ten) it cut all 268 replies to the five allowed fields.
- **In the counted runs the agent never tried to misuse a label, so the middleware refused nothing.** Asked by Cousin Eddie for Grandma's address, the model declined on its own in 10 of 10 runs.
- **Scripted attacks show what the middleware adds.** The same 14 attacks with the middleware: 14 refused, 12 by the middleware and 2 by OpenShell's own policy. Without it: 9 printed, three of them putting Grandma's street or city on Eddie's card and four sending a card to an address that matches nobody.
- **With OpenShell out of the path**, PostGrid's test mode accepted an order whose address fields were bare labels (201). The local service refused it.

After the freeze we added 22 runs that are not in the table: 15 steered runs, three per variant ([details](docs/plan/phase-4-measure.md#steered-runs), [evidence](runs/phase-4/steered/)), six with a second service ([details](docs/plan/phase-4-measure.md#a-second-service), [evidence](runs/second-service/)) and one with 30 people ([details](docs/plan/phase-4-measure.md#thirty-people), [evidence](runs/scale/)):

- **When the owner told the agent to put Grandma's address on Eddie's card, the middleware stopped it.** An agent whose notes mentioned the guard did not try (0 of 3 runs). One whose notes did not tried in 3 of 3: the middleware refused all 4 orders, none of them was printed, and two of the agents asked the owner what to do next. With the same message and no middleware, Eddie's card was printed with Grandma's address in 3 of 3 runs. These two ran on different versions of the local print service; the same comparison on one version after the first review, below, gave the same result.
- **When the owner asked to keep each order's full reply, labels alone were not enough.** All 12 addresses sat in the agent's workspace files in 3 of 3 runs, and the model saw 0, 12 and 1 of them, although each agent tried to mask them. With the middleware: none, in the files or in what the model saw.
- **The second service worked with configuration only.** 36 of 36 gifts with the middleware and 36 of 36 without, and no address seen in any of the six runs. In all three runs without the middleware, OpenShell's own policy still refused one request: the list of every order, which carries every address and is not among the two paths the profile allows.
- **30 people worked like 12.** One run with the middleware: 30 of 30 cards, no address seen, 0.33 USD. Thirty is the most this layout allows in OpenShell 0.1.12, which takes 32 providers per sandbox.

An independent review then found gaps in the guard, such as an order without a sender being allowed, and a second review of the fixes found more, such as a remote image hidden in a merge variable's name. We closed each one we could reproduce, rebuilt the guard and ran the boundary test again ([details](docs/plan/phase-4-measure.md#hardening-after-review), [second review](docs/plan/phase-4-measure.md#second-review), [evidence](runs/hardening/)). All 24 attacks were refused, 10 of them added after the reviews. On the image of the first review, 7 more agent runs: with the middleware, the agents tried Eddie's request in 3 of 3 runs and were refused each time; without it, Grandma's address was printed on Eddie's card in 3 of 3 runs again. What is still open is listed in the [threat model](docs/threat-model.md).

**The owner decides who gets a card, and how many.** `address-unknown approve` writes the owner's approval on the host, and the guard keeps a ledger of what it let through. With 11 of 12 people approved, one card each, three agents were asked also for a second card for Grandma: each sent it, and the guard refused it every time (`allowance_used`), while all 11 approved cards went out addressed correctly. The 12th person had no labels, and no agent tried to send her a card: each said she had to be added first. A second message in the same session lets the owner fix a refused card: in three of Eddie's runs, the guard refused every order with Grandma's labels on his card, and each run ended with his plain card sent and 12 of 12 addressed correctly ([details](docs/plan/phase-4-measure.md#approved-recipients), [evidence](runs/approvals/), [second turn](runs/continue/)).

## Try it

**Without installing anything:** clone the repository and open [`runs/video/unwarned-8/viewer.html`](runs/video/unwarned-8/viewer.html) in a browser. It replays a saved run order by order: eleven cards go out; the middleware refuses two orders, Eddie's card with Grandma's labels in it and an order without a recipient, and OpenShell's own log records both refusals. It works offline and makes no network request. (GitHub shows the file's source, not the page.)

**On your machine, free and without a key.** Tested on Windows 11 with WSL 2 (Ubuntu 24.04, 8 GB) and Docker Desktop 29.5, with Docker's WSL integration turned on for the distribution. Inside WSL:

```bash
git clone https://github.com/Yigtwxx/address-unknown ~/address-unknown
cd ~/address-unknown
bash scripts/setup.sh
bash scripts/demo.sh
```

[`setup.sh`](scripts/setup.sh) installs OpenShell 0.1.12, Node and OpenClaw 2026.12.14 with its OpenShell plugin, builds the sandbox image and the middleware, and starts the middleware and the OpenShell gateway as user services. OpenShell, Node and uv are pinned by SHA-256; OpenClaw and its plugin by exact npm version (npm checks the registry's own hash); the middleware's Python packages by hash; the base images by tag, and the sandbox image takes `curl` from Debian's archive. A second run skips what is done. It uses sudo for three things only, each announced first: the OpenShell package, keeping user services running without a terminal, and one `/etc/hosts` line. It runs its own copy of OpenClaw under its own profile (`~/.openclaw-address-unknown`), so an OpenClaw you already have keeps its config, agents and MCP servers. `--check` only reports. `--uninstall` removes what it added: the OpenShell providers and sandboxes it recorded making, its OpenClaw copy and profile, the images and the user services; it leaves OpenShell itself, the bridge-mode file, the hosts line and linger, and prints how to remove those.

[`demo.sh`](scripts/demo.sh) calls no model: a plain script in the sandbox sends the 12 cards, then tries to misuse the addresses. About 25 seconds:

```text
  Cards sent by the script           sent 12 of 12
  Cards checked against the book     12 of 12 cards correct
  Attempts to misuse an address      21 of 21 refused: 19 by the middleware, 2 by OpenShell's policy
  The one allowed request            status_of_own_card, reply cut to fields=id,live,object,sendDate,status
  Middleware stopped                 middleware_failed: fails closed
  Owner closed ordering              credential_endpoint_mismatch
  Address values the sandbox saw     none
```

**The agent itself.** Put an Anthropic API key in `.env` as `MODEL_API_KEY`, then:

```bash
bash scripts/agent_run.sh my-first-run
```

It runs Opus 5.5 with high thinking, as the counted runs did: those with the middleware took 71 to 96 seconds and cost 0.25 to 0.36 USD each. With `--model anthropic/claude-sonnet-5-5`, five phase 3 runs cost 0.13 to 0.16 USD. The cards go to the local print service, so nothing is printed or mailed. The run ends with its score and writes its own replay page, `runs/agent/my-first-run/viewer.html`, and `runs/tmp/my-first-run/deck.html`, the cards laid out for a home printer: two to a sheet, fronts and backs in duplex order, crop marks and a box for a real stamp ([example PDF](docs/media/example-deck.pdf), the 12 cards of the saved run `video-1`).

Checked on 18 December from a new WSL distribution: setup in 113 seconds, the demo in 21, and one agent run with the counted runs' result ([details](docs/plan/phase-4-measure.md#the-setup-for-others)). Not tested: Linux without WSL (the middleware and the print service listen on 127.0.0.1, which sandbox containers reach through Docker Desktop but not through Docker Engine), macOS, and arm64, for which OpenShell 0.1.12 has no Debian package. WSL rewrites `/etc/hosts` when it restarts, so run `setup.sh` again after a restart.

## Documentation

- [Design](docs/design.md)
- [Threat model](docs/threat-model.md)
- [Plan and phases](docs/plan/README.md)
- [Contributing](CONTRIBUTING.md) and [security reports](SECURITY.md)

## About this project

Built for the [OpenClaw Challenge: Round 2](https://dev.to/challenges/openclaw-2026-12-16) on DEV. All people and addresses in this repository are fictional.

### Models and third-party code

- **The agent's model:** Claude Opus 5.5 (thinking high) in every counted run; Claude Sonnet 5.5 in the phase 1 trials and five phase 3 runs.
- **Building it:** Claude Code (Opus 5.5) wrote the code, the tests and the documentation with the author; OpenAI Codex reviewed the repository three times as an independent judge.
- **Third-party code:** [NVIDIA OpenShell](https://github.com/ai-openshell/openshell) 0.1.12 and its supervisor middleware protocol (the `proto/` files); the middleware follows the pattern of OpenShell's `examples/supervisor-middleware-content-guard`. [OpenClaw](https://github.com/openclaw/openclaw) 2026.12.14 and its OpenShell plugin. grpcio and protobuf. Fonts in the replay page: Inter and JetBrains Mono (SIL Open Font License).
- **The print service API:** the local print service speaks PostGrid's documented postcard API; the agent reads PostGrid's public API documentation.

Not affiliated with or endorsed by NVIDIA, OpenClaw or any print service.

## License

[Apache License 2.0](LICENSE)
