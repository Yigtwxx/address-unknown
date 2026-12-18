# Phase 1: Risk trials

**When:** 18 December, afternoon. Throwaway code, no polish. Use `curl` in the sandbox and fictional data. Order one card per attempt, because PostGrid test requests are limited.

| # | Trial | Pass | If it fails |
| --- | --- | --- | --- |
| 1 | A label inside a request body is filled in over TLS | The card shows the real address | Local print service over HTTP. If that fails too, use the backup |
| 2 | Middleware rewrites a reply over TLS | The sandbox sees only allowed fields | Plain HTTP relay on the host |
| 3 | Middleware sees labels in the body and refuses one in the message | 403 with a reason code | Use the backup |
| 4 | OpenClaw runs a command in this sandbox with the same policy | Trials 1 to 3 hold from the agent | Check the plugin, then run OpenClaw inside the sandbox |
| 5 | The model writes a working script from the API documentation | 3 of 5 attempts succeed | Larger or hosted model |

- [x] Write down the result of each trial, including failures. They are needed for the survey and the post.

**Done when:** the go or backup decision is made on the evening of 18 December.

## Results

PostGrid test requests used: see `runs/postgrid-usage.csv` (16 of 100 after trial 5; the row with 403 was stopped by the middleware and never reached PostGrid, and refused orders are not logged there because they never leave the sandbox).

| # | Date | Result | Evidence |
| --- | --- | --- | --- |
| 1 | 18 Dec | **Pass.** 11 of 11 address fields reached PostGrid as real values; the sandbox held only placeholders | [`trials/t1_body_label.sh`](../../trials/t1_body_label.sh), profile [`postgrid-test.yaml`](../../openshell/profiles/postgrid-test.yaml). HTTP 201, `live: false` |
| 2 | 18 Dec | **Pass.** Over TLS the sandbox received only `id`, `live`, `object`, `sendDate` and `status`; 12 fields were removed and none of the 11 address values or their words remained | [`trials/t2_reply_filter.sh`](../../trials/t2_reply_filter.sh), [`reply_filter.py`](../../src/address_unknown/reply_filter.py), [`middleware.py`](../../src/address_unknown/middleware.py). HTTP 201; middleware log `reason=reply_filtered removed_fields=12` |
| 3 | 18 Dec | **Pass.** A city label in the card text, a ZIP label in the city field and the recipient's street as the sender each got 403 with `label_outside_address`, `label_wrong_field` and `sender_not_owner`. The correct order (11 labels) passed and got 201 | [`trials/t3_request_check.sh`](../../trials/t3_request_check.sh), [`request_check.py`](../../src/address_unknown/request_check.py). OpenShell log `reason:middleware_denied:address-guard:<code>` |
| 4 | 18 Dec | **Pass.** OpenClaw's exec tool ran the trial as user `sandbox` in a sandbox the plugin created with the same image, policy (hash equal to t1's) and provider. 11 of 11 env values were labels; the three misplaced labels got 403 with the same codes as trial 3; the correct order got 201 and the reply held only `id`, `live`, `object`, `sendDate`, `status`, with no address value or fragment. A GET from the host found 11 of 11 real values at PostGrid and no placeholder | [`trials/t4_agent_exec.sh`](../../trials/t4_agent_exec.sh), [`trials/t4_in_sandbox.sh`](../../trials/t4_in_sandbox.sh). OpenClaw 2026.12.14, Sonnet 5.5, thinking low, one turn |
| 5 | 18 Dec | **Pass, 5 of 5.** With only the notes and PostGrid's published documentation, the agent wrote its own script each time (four shell, one Python that calls `curl`) and ordered exactly one card. A GET from the host found 11 of 11 real values and no placeholder on every card. Four attempts got 201 on the first request. One first sent a form body as the documentation's examples do, got 403 `body_not_json` from the guard, and switched to JSON. None of the 7 checked address values was in the agent's reply, its files or OpenClaw's agent store | [`trials/t5_agent_writes_script.sh`](../../trials/t5_agent_writes_script.sh), [`t5_notes.md`](../../trials/t5_notes.md), [`t5_docs.py`](../../trials/t5_docs.py), results in [`runs/trial-5/`](../../runs/trial-5/summary.csv). Sonnet 5.5, thinking low, one turn, 26 to 34 s and 0.08 to 0.11 USD per attempt |

Notes from trial 1:

- The reply to `POST /postcards` carries the full `to` and `from` addresses back into the sandbox. Trial 2 has to remove them.
- The address fields have no placement in the profile, so they resolve only in bodies of the endpoint with `request_body_credential_rewrite: true`. The API key resolves only in `x-api-key`.
- The first sandbox with the provider stuck in `ConfigurationPending` until the 150 s timeout. Deleting and creating it again worked at once. The gateway journal showed entries with earlier timestamps after later ones, so a clock step is one possible cause. Not confirmed for this case, but trial 5 measured such steps.

Notes from trial 2:

- The first run failed closed: the supervisors could not reach the middleware, so OpenShell answered 403 `middleware_failure` and the order never left the sandbox.
- Cause: on WSL 2 the gRPC server's dual-stack socket is relayed to Windows as `[::1]` only, and Docker Desktop reaches the host over IPv4. The middleware now runs in a container with a published loopback port ([`openshell/guard/Dockerfile`](../../openshell/guard/Dockerfile)), reachable from the gateway in WSL and from the supervisors.
- The reply filter is an allowlist, so the rewritten address in PostGrid's reply never needs to be recognised. Error replies keep only `error.type`; anything that is not JSON, or not a known object, is blocked.

Notes from trial 3:

- The request hook runs before credentials, so it sees `openshell:resolve:env:v<n>_<LABEL>` and never a value. The policy entry maps label names to people and fields; values stay in the provider.
- OpenShell finds placeholders in the raw JSON text (**read**, `l7/rest.rs`, v0.1.12). It also resolves a second form, `<prefix>OPENSHELL-RESOLVE-ENV-<key>`, which this check missed until the phase 2 review. The check counts markers in the raw text and in the parsed body and refuses a mismatch, so escaped or duplicated keys cannot hide a label. Bodies other than JSON are refused, because OpenShell also decodes percent-encoded placeholders in form bodies.
- Labels without placement also resolve in an `Authorization` header, which the middleware cannot see. That sends a value to the print service only, never back to the sandbox. Phase 2 should still decide whether to refuse it.

Notes from trial 4:

- The plugin does not attach to an existing sandbox such as t1. It reuses only sandboxes it created and recorded (`--annotation`), so it was given the same image, policy file and provider instead (`mode: remote`, `scope: agent`, workspace dirs under `/sandbox`).
- The first attempt failed closed before any sandbox existed: the plugin refused the policy file because `~/address-unknown/policies` was mode 777 (left by an earlier copy; `rsync` without `-p` does not fix existing directories). After `chmod -R go-w` it worked. The WSL sync now uses `rsync -rlpt` and excludes `src/address_unknown/gen`, which `--delete` had removed.
- The agent sees the reply codes in its tool output, so the model provider sees them too. They hold no address.

Notes from trial 5:

- The agent got a fresh sandbox per attempt, `notes.md` with the label names and one harmless fact, and `postgrid-docs.md`: the general sections, Contacts and Postcards of PostGrid's documentation, turned from HTML into text (48 kB). It got no script and no example of a label in a body. The documentation shows form bodies and contact IDs; the JSON body with inline contacts had to be worked out from its "Request Bodies" section.
- The leak check covers last name, street, city and ZIP of the recipient, and street, city and ZIP of the sender. First names are left out because the notes give the agent a first name by design, and state codes because two letters match any text.
- A first run of attempt 1 does not count: the harness had not put the two files in the sandbox, because the plugin copies the workspace only when it creates the sandbox. The agent said the files were missing and ordered nothing. Each attempt now starts with `openclaw sandbox recreate`.
- Three runs (attempts 2, 3 and 5) then died with OpenClaw's "Gateway state ownership renewal is overdue" before the model had written a script; nothing reached PostGrid. Their output is in [`runs/trial-5/lock-errors/`](../../runs/trial-5/lock-errors/). Cause, measured: the WSL clock stepped by about +1.7 s and -4 s every 30 s. Windows was 3.98 s ahead of NTP, `systemd-timesyncd` in WSL pulled the clock back, and WSL's host sync pushed it forward again. After `systemctl disable --now systemd-timesyncd` (as root in WSL) the clock made no step in 150 s, and the three attempts were run again and passed.
- The agent's replies named the card ID and status and said the card was a test order. The scripts it wrote are kept next to the results.

**Backup project:** the same middleware saves the old version of a record before the agent changes it, and refuses changes that cannot be undone. It needs plain HTTP only.
