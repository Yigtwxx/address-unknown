# Design

Statements marked **tested** were tried on the date given. Statements marked **read** come from documentation or source code. Everything else is a plan.

## Goal

An OpenClaw agent completes a real mailing task for a list of people while their names and addresses never enter its context.

**In scope:** postcards, 12 fictional people, one real print API in test mode, and a local stand-in for repeatable runs.

**If time allows:** one second service, to show that the boundary is not tied to a single API. Done after the phase 4 freeze: a local gift delivery service, added with configuration only ([phase 4](plan/phase-4-measure.md#a-second-service)).

**Out of scope:** real mailings, real people, finding addresses inside incoming mail, and a polished user interface.

## Parts

| Part | Runs | Job |
| --- | --- | --- |
| Address book | Host | Holds the real values and loads them into OpenShell, one provider per person (**tested** 18 Dec; OpenShell 0.1.12 takes at most 32 credentials per provider and 32 providers per sandbox, so at most 30 people) |
| OpenClaw agent | Host, with commands in the sandbox | Reads the notes and API documentation, writes messages and its own script |
| OpenShell sandbox | WSL 2 | Runs the script, limits destinations, replaces labels with real values |
| Middleware | Host, Python | Checks orders and filters replies |
| Viewer | Host | Shows what the agent saw next to the printed card |

## What the agent gets

- A notes file with a nickname and harmless facts for each person, such as "Grandma: loves her garden".
- Label names, such as `GRANDMA_NAME`, `GRANDMA_LINE1` and `GRANDMA_ZIP`, and the owner's own set for the return address, such as `SENDER_LINE1`. Inside the sandbox their values are OpenShell placeholders.
- The print API documentation.

## An order, step by step

1. The agent's script sends a create-postcard request with one person's labels in the recipient block and the owner's labels in the sender block.
2. Network policy allows only the create path and the status path on the print host. Listing stored addresses and downloading proofs are not allowed.
3. The request check runs before real values exist, so it sees labels only. It refuses the order when:
   - the recipient block holds anything but the labels of one person on the list;
   - the sender block holds anything but the owner's labels, because Grandma's label there would print her address on Eddie's card;
   - a label sits in the wrong field;
   - a label appears anywhere else, for example in the message, the path or the query;
   - the sender block is missing;
   - the order has a field the service's configuration does not list, such as an express option or a stored template, or a listed field of the wrong type;
   - the card text refers to another host or holds a label, as sent or after any round of filling in the order's own merge variables;
   - the body is empty, unless the request only reads (`GET`);
   - the body cannot be read in full.
4. OpenShell fills in the real values for this host, port and path (**read**, v0.1.12).
5. The reply filter passes only an allowlist: the order's ID, object type, live flag, status and send date. Each kept field must have its configured shape (an ID that starts with the reply's object name, one of the service's status words, a boolean or an ISO date), so a name, a town or a ZIP code in a kept field blocks the reply. Reply headers outside a short list are removed. Error replies are reduced to a status and a code.
6. Any failure in the middleware blocks the exchange.

The rules after "the sender block is missing" and the reply formats and headers were added on 18 December, after the phase 4 measurements, following an independent review, and tightened after a second one. The counted runs used the earlier version; see phase 4, "Hardening after review" and "Second review".

## Why replies need a filter

**Tested on 17 December 2026** with the documented example request and public test key in Lob's API documentation:

- The reply repeats the full recipient and sender address.
- The text changes on the way: `210 King St` came back as `210 KING ST # 6100`, and the ZIP code gained four digits. Searching for the original text would miss it.
- Ordering with a saved address ID also returns the full address.
- The reply links to a PDF proof that shows the address.

Labels alone therefore protect only the outgoing half.

## Choice of print service

Lob asks for a work email at sign-up, so it may not be available. The middleware takes the host, the recipient and sender fields and the reply allowlist from configuration, which keeps the service replaceable.

1. PostGrid in test mode. Its reply format was tested in phase 3: one agent run, 12 of 12 cards, every reply cut to the allowed fields (`runs/phase-3/postgrid-1`). Its free tier lists 100 test requests (**read**), so development and counted runs use the local service instead.
2. Lob, if an account becomes available.
3. A local print service that returns the full address in changed form and renders a card (**built** 18 Dec, `src/address_unknown/print_service.py`). The measurements alone need at least 240 orders. The post will say which results came from it.

## Approaches considered

| Approach | Why not |
| --- | --- |
| Tell the model to keep addresses secret | The addresses still reach the model and its host |
| Host-side `send_card` tool | Fair for one service. Kept as a measured comparison |
| Hide known text in replies | Misses addresses that the service has rewritten |
| **Labels plus checks in both directions** | **Chosen** |

## Open questions

1. ~~Does reply filtering work over TLS?~~ Yes (**tested** 18 Dec, phase 1 trial 2), and over plain HTTP to the local print service (phase 2).
2. ~~Does the middleware see labels inside request bodies as expected?~~ Yes (**tested** 18 Dec, phase 1 trial 3).
3. Can a small local model write a working script, or is a hosted model needed? Sonnet 5.5 did, 5 of 5 (phase 1 trial 5). Two 30B open models on an 8 GB laptop GPU did not, in 4 runs ([phase 4](plan/phase-4-measure.md#a-local-model)); a larger local model is not tried.
4. ~~Which second service shows the point best?~~ One whose API differs in every name, so nothing can be shared by accident: a local gift delivery service (**tested** 18 Dec, 6 runs, [phase 4](plan/phase-4-measure.md#a-second-service)). A second real vendor is not tried.
