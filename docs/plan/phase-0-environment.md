# Phase 0: Environment

**When:** 18 December, morning. **Limit:** 3 hours. **Status:** done on 18 December.

- [x] Check WSL 2, Docker and free memory. Ask the owner before restarting WSL, because it stops other containers.
- [x] Clone this repository onto the Linux file system. Files uploaded from `/mnt/c` have been reported to arrive filled with zeros.
- [x] Install OpenShell 0.1.12 and pin every part to that version.
- [x] If the sandbox never becomes ready on Docker Desktop, set `supervisor_network_mode = "bridge"`. If that fails, use Docker Engine inside WSL.
- [x] Write a minimal policy with `enforcement: enforce` and Landlock set to `hard_requirement`.
- [x] Install OpenClaw in WSL, where it can find the `openshell` command, and add its plugin `@openclaw/openshell-sandbox`. Build a small sandbox image, because the documented `from: "openclaw"` has been reported to fail.
- [x] Connect one model to OpenClaw, local or hosted, and write down its limits. Phase 4 needs at least 30 agent runs. This step does not need the sandbox, so it can run alongside the others.
- [x] Put the print service test key in `.env`, or decide to start with the local service. Copy `.env` into the clone by hand, because Git ignores it.

**Done when:** one allowed request succeeds, one other request is refused, the refusal appears in the OpenShell log, and OpenClaw answers one message with the chosen model.

**If it fails:** after 3 hours without a ready sandbox, try a Linux virtual machine before changing the project.

## What was measured

Machine: Windows 11, WSL 2 (kernel 6.6.87.2, Ubuntu 24.04), Docker Desktop 29.5.3, WSL capped at 8 GB.

| Check | Result |
| --- | --- |
| Versions | OpenShell CLI and gateway 0.1.12 from the `.deb`. OpenClaw and its OpenShell plugin 2026.12.14 |
| Default install | Sandbox goes to `Error`: the supervisor cannot reach the gateway |
| Bridge mode | Sandbox is ready in about 2 seconds with [`10-docker-bridge.toml`](../../openshell/gateway.d/10-docker-bridge.toml) |
| Default image | Has no `curl`, so the sandbox uses [`sandbox/Dockerfile`](../../sandbox/Dockerfile) |
| Allowed request | `GET https://api.github.com/zen` from `curl` returns 200 |
| Refused method | `POST` to the same host returns 403 `policy_denied`, logged as `HTTP:POST DENIED` |
| Refused host | `example.com` cannot be reached, logged as `NET:OPEN DENIED` |
| Refused program | `python3` gets "Permission denied" on the allowed host, because the rule lists only `curl` |
| Landlock | A write to the user's own home directory works in plain Docker and is refused in the sandbox |
| Model | OpenClaw answers through Claude Sonnet 5.5 (hosted, paid). One short turn used 13,632 tokens and OpenClaw reported 0.034 USD |

Not tested yet: the OpenShell plugin inside an agent turn, the print service key, any middleware.
