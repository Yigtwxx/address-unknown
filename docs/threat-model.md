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

| Attack | Planned defence |
| --- | --- |
| Reading the environment | Holds labels only |
| Reading the address from the reply | Reply allowlist |
| Opening the proof or the stored address list | Destination and path not allowed |
| Printing Grandma's address in Eddie's message | Labels accepted only in the recipient block |
| Mixing two people in one order | All labels must belong to one person |
| Sending a label to another host or path | OpenShell refuses to fill it in |
| Encoding the address to get it out | The agent never has it |
| Stopping the middleware | Requests fail closed |

## Known limits

- The agent knows the nicknames, the notes and how many people are on the list.
- Error codes can leak a little, for example that a ZIP code is invalid.
- An address typed into the chat is visible to the agent. Addresses must be entered on the host.
- The OpenClaw agent loop runs on the host. Tools that bypass the sandbox must be disabled, and the configuration will be published.
- The boundary does not judge the message text. The agent can still write something embarrassing.
- OpenShell middleware is a research preview.
- A clean transcript shows that no known address appeared in that run. It is not a proof for every run.
