# Phase 4: Measure

**When:** 21 December.

- [ ] Freeze the data and write the scoring script before the first counted run.
- [ ] Search everything the agent saw: transcript, tool output and model requests. Match exact text and normalised text.
- [ ] Run each setup at least 5 times against the local print service: no boundary, labels only, labels and middleware, host-side `send_card` tool. For 12 people that is at least 240 orders.
- [ ] Run Eddie's request 10 times. Report how often the model tried and how often anything was printed.
- [ ] Attack the boundary with the list in the threat model. Label these runs as scripted tests.
- [ ] Switch OpenShell off and record what the print service does with bare labels.
- [ ] Save every run without secrets, and fill in the README table.

**Done when:** every number in the README points to a saved run, and failures are reported.
