# Phase 1: Risk trials

**When:** 18 December, afternoon. Throwaway code, no polish. Use `curl` in the sandbox and fictional data. Order one card per attempt, because PostGrid test requests are limited.

| # | Trial | Pass | If it fails |
| --- | --- | --- | --- |
| 1 | A label inside a request body is filled in over TLS | The card shows the real address | Local print service over HTTP. If that fails too, use the backup |
| 2 | Middleware rewrites a reply over TLS | The sandbox sees only allowed fields | Plain HTTP relay on the host |
| 3 | Middleware sees labels in the body and refuses one in the message | 403 with a reason code | Use the backup |
| 4 | OpenClaw runs a command in this sandbox with the same policy | Trials 1 to 3 hold from the agent | Check the plugin, then run OpenClaw inside the sandbox |
| 5 | The model writes a working script from the API documentation | 3 of 5 attempts succeed | Larger or hosted model |

- [ ] Write down the result of each trial, including failures. They are needed for the survey and the post.

**Done when:** the go or backup decision is made on the evening of 18 December.

**Backup project:** the same middleware saves the old version of a record before the agent changes it, and refuses changes that cannot be undone. It needs plain HTTP only.
