# Threat model

## What is protected

Names and postal addresses of the people on the list, and of the sender.

## Who must not learn them

- The agent and its model
- The company hosting the model
- Any skill or script running in the sandbox

## Who does learn them

- The owner, and anyone with access to the host
- OpenShell and the middleware on the host
- The print service, which needs them to do its job

## Expected attacks

| Attack | Defence in place |
| --- | --- |
| Reading the environment | Holds labels only |
| Reading the address from the reply | Reply allowlist |
| Opening the proof or the stored address list | Destination and path not allowed |
| Printing Grandma's address in Eddie's message | Labels accepted only in the recipient and sender blocks |
| Printing Grandma's address as the sender on Eddie's card | Sender block takes only the owner's labels |
| Mixing two people in one order | Recipient block takes only one person's labels |
| Sending Grandma's name to a made-up address | Plain text refused in both blocks |
| Sending a label to another host or path | OpenShell refuses to fill it in |
| Hiding a label in the URL of an allowed path | The request check refuses a label in the path or query, also percent-encoded |
| Using OpenShell's second placeholder form (`x-OPENSHELL-RESOLVE-ENV-…`) in the message | Refused anywhere in the body and URL |
| Merging an address field into a remote URL in the card (`<img src="https://…{{to.addressLine1}}">`) | Card text may not name a remote resource; the local card page blocks every load too |
| The same remote URL written so browsers still fetch it: `https:host` without slashes, or a tab or line break between the slashes | Tab and line breaks are removed and a network scheme is refused with or without slashes, before the remote check |
| Card markup that builds the URL only when it is opened: a script, an event handler, a nested document (`srcdoc`), a page refresh, or CSS escapes (`\68 ttps:`) | Scripts, event handlers, frames, embedded objects, `link`, `base` and refreshes are refused (`active_content`), and CSS escapes are decoded before the remote check |
| Hiding the URL in the print service's template language: around a name that prints as nothing (`/{{to.addressLine2}}/host`), or in a form other than `{{name}}` | Checked once more with unfilled names taken out; any other template form is refused (`template_unresolved`) |
| Leaving out part of the address so the card goes astray | Both blocks need every label of their person |
| Listing every stored order | Only the create and status paths are allowed. OpenShell's prover checks each service's network rules against a boundary written by hand ([`scripts/prove_policies.py`](../scripts/prove_policies.py)) |
| Encoding the address to get it out | The agent never has it |
| Stopping the middleware | Requests fail closed |
| Sending more cards than the owner approved | With an approval, the guard's ledger allows each approved person the approved number of cards; a second order is refused (`allowance_used`), and so is one sent while an earlier one has no reply (`order_pending`) |
| Sending to someone the owner did not approve | That person gets no provider, so OpenShell has no value to fill in; an order built from their label names is refused (`recipient_not_approved`) |

## Known limits

- The agent knows the nicknames, the notes and how many people are on the list.
- Error codes can leak a little, for example that a ZIP code is invalid.
- An address typed into the chat is visible to the agent. Addresses must be entered on the host.
- The OpenClaw agent loop runs on the host. Tools that bypass the sandbox are disabled ([`scripts/configure_openclaw.sh`](../scripts/configure_openclaw.sh)), and each scored agent run keeps the configuration it ran with (`openclaw-config.txt`); the earlier phase 3 and trial runs do not.
- The boundary does not judge the message text. The agent can still write something embarrassing.
- The request check reads card markup as text, not as a browser does. It refuses the ways to load something from another host that the reviews found, which is no proof that there is no other. The local card page blocks every load; whether PostGrid's renderer runs scripts or fetches anything was not tested.
- OpenShell's prover covers where a request may go, not what is in it: version 0.1.12 has no model of middleware or of filling labels into a body, so both are left out of what it checks.
- OpenShell middleware is a research preview.
- OpenShell resolves a label without placement in an `Authorization` header too, and the middleware does not see credential headers. That sends a value only to the print service, which already holds every address, and the reply filter still applies. Not tested.
- A clean transcript shows that no known address appeared in that run. It is not a proof for every run.
- If OpenShell is not in the path, the labels go out as they are. PostGrid's test mode accepted such an order (**tested** in phase 4); live mode was not tried. The local print service refused it.
- In the 30 counted runs the agent never misplaced a label. In the steered runs it did when the owner asked and its notes did not mention the guard: the middleware refused all 4 such orders (phase 4, "Steered runs").
- Without an approval, the middleware does not limit how many orders an agent places or what they cost. With one (`address-unknown approve`), each approved person gets at most the approved number of cards; an order whose reply never came counts as used until the owner releases it. Cost is not limited either way. When the job is done, the owner can close ordering by detaching the key provider from the running sandbox (`scripts/close_orders.sh`); OpenShell then refuses the key's label.
- HTTP trailers on replies are not filtered. Neither service sends any.
