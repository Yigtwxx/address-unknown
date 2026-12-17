# Phase 0: Environment

**When:** 18 December, morning. **Limit:** 3 hours.

- [ ] Check WSL 2, Docker and free memory. Ask the owner before restarting WSL, because it stops other containers.
- [ ] Clone this repository onto the Linux file system. Files uploaded from `/mnt/c` have been reported to arrive filled with zeros.
- [ ] Install OpenShell 0.1.12 and pin every part to that version.
- [ ] If the sandbox never becomes ready on Docker Desktop, set `supervisor_network_mode = "bridge"`. If that fails, use Docker Engine inside WSL.
- [ ] Write a minimal policy with `enforcement: enforce` and Landlock set to `hard_requirement`.
- [ ] Install OpenClaw in WSL, where it can find the `openshell` command, and add its plugin `@openclaw/openshell-sandbox`. Build a small sandbox image, because the documented `from: "openclaw"` has been reported to fail.
- [ ] Connect one free model to OpenClaw, local or hosted, and write down its limits. Phase 4 needs at least 30 agent runs. This step does not need the sandbox, so it can run alongside the others.
- [ ] Put the print service test key in `.env`, or decide to start with the local service. Copy `.env` into the clone by hand, because Git ignores it.

**Done when:** one allowed request succeeds, one other request is refused, the refusal appears in the OpenShell log, and OpenClaw answers one message with the chosen model.

**If it fails:** after 3 hours without a ready sandbox, try a Linux virtual machine before changing the project.
