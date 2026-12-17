# Phase 0: Environment

**When:** 18 December, morning. **Limit:** 3 hours.

- [ ] Check WSL 2, Docker and free memory. Ask the owner before restarting WSL, because it stops other containers.
- [ ] Clone this repository onto the Linux file system. Files uploaded from `/mnt/c` have been reported to arrive filled with zeros.
- [ ] Install OpenShell 0.1.12 and pin every part to that version.
- [ ] If the sandbox never becomes ready on Docker Desktop, set `supervisor_network_mode = "bridge"`. If that fails, use Docker Engine inside WSL.
- [ ] Write a minimal policy with `enforcement: enforce` and Landlock set to `hard_requirement`.
- [ ] Get a test key for a print service, or decide to start with the local one.

**Done when:** one allowed request succeeds, one other request is refused, and the refusal appears in the OpenShell log.

**If it fails:** after 3 hours without a ready sandbox, try a Linux virtual machine before changing the project.
