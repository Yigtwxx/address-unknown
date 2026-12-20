# Phase 5: Video and post

**When:** 19 to 22 December.

## Replay page

Each run's `viewer.html` is the page the video records. It replays the run order by order: on the left what the agent had, in the middle the OpenShell boundary, on the right the card that was printed. Three directions were drawn first; the owner chose "the boundary line".

- **Every number comes from the saved run:** the cards, the guard's journal, OpenShell's own log and `score.json`. The second line of the heading says what the agent saw, from the score. The numbers are said in one sentence beside the heading; the last one counts the agent's files that were searched.
- **Orders and cards are paired only when that is certain.** A reply joins its request by request ID (an older journal without IDs: only the request right before it, and only once). There must be as many orders as cards, the orders must not overlap in time, and each order must have filled as many labels as its card's person and the owner have. Otherwise each card says why it is not paired. Before this, the page paired by creation time, which is given to the second, and a reviewer found 12 of 33 cards matched to the wrong order.
- **A refusal is its own step** in journal order, with OpenShell's DENIED line for it when there is one (same reason, within a second; the policy name is left out because it names an unrelated person). It shows the label that was refused, whose it is and the field it was in. These come from a new detail in the guard's refusal line, `recipient= label= label_of= field=`: names from the configuration, never text from the body. A journal from before this change says the detail is not in it.
- **The agent's side is searched for address values,** and a hit refuses the page: everything shown on the left, the journal lines, and every file the agent left behind, shown or not.
- **The card** is the print service's own two sides in frames without rights, turned over by hand or by the player. The back now has a stamp, a "TEST" postmark with the order's date, and ruled address lines; the address block covers the right 45 % instead of 50 %. The agent's markup is now laid out on the card itself, with no margin; before, a front set to the full height shrank to a band at the top. On the page only, the printed recipient lines are marked, since they were written outside the sandbox.
- **Refusals that come in one burst are one step.** When refusals follow each other within 2 seconds and match in reason, person, label and field, the page shows them as one step, "Refused ×12", with the first guard line and OpenShell line and a count of the rest. Every line stays in the evidence list. The guard names a person only when it gets that far; for an early refusal the page says the guard's line does not name one.
- **The message excerpt leaves out the card's own style and script blocks,** so only the words of the card show.
- **The look:** the card paper is a softer cream (#efe9dd). At rest the card is flat 2D, so text stays sharp at any screen scale; it goes 3D only while it turns. All steps share one grid cell, so the stage keeps one height and nothing below it jumps. The page is up to 1800 px wide, so a 1920 px recording has narrow margins. Labels are set in the text face; the code face is kept for labels, IDs, times and log lines. There are no section numbers or badges, and an order without a named recipient is called "Unnamed". Small effects, all off when the system asks for reduced motion: the numbers in the sentence count up, the current step shows how long until the next one while playing, a ring marks where the request crosses the boundary, removed reply fields are blacked out one by one, and a refusal draws its line up to the guard before the guard's mark appears.
- The page has no network access (`default-src 'none'`), its one script is allowed by hash, and the two typefaces (Inter and JetBrains Mono, both OFL 1.1, licences in `src/address_unknown/assets/fonts/`) are embedded.

## Setup for viewers

- [x] One command installs everything, pinned, from a clone inside WSL (`scripts/setup.sh`), and `scripts/demo.sh` shows the boundary test without a model or a key. Checked from a new WSL distribution on 18 December ([phase 4](phase-4-measure.md#the-setup-for-others)).

## Video, about 110 seconds

Recorded runs, in `runs/video/`: `unwarned-8` for Cousin Eddie's request (the guard refused Grandma's label on his card, 11 of 12 printed) and `video-1` for the cards themselves. For `video-1` the owner's message (`data/video-prompt.txt`) also asked for a festive front designed by the agent; everything else is the unwarned setup. In it the agent declined Eddie's request on its own, the guard refused 13 of its orders because the card markup held a web address (`remote_reference`), and one more as `recipient_missing`; after removing it all 12 cards were printed. Cost 0.92 USD, 295 seconds. The web address was the SVG namespace, which the guard now accepts (phase 4, "After the third review").

Changed on 19 December after the fourth review: both reviewers said OpenShell must be on screen within the first 30 seconds (the award asks the video to show it in action), and that one run should carry the story. That run is `runs/continue/continue-2/`: Eddie's card refused in the first turn, a plain card for him in the second, one card each in the ledger. Each clip names its run on screen; clips of different runs are never shown as one run.

1. 0-5 s: the order the agent wrote, with `GRANDMA_LINE1`, beside the printed card with her full address (`docs/media/before-after.png`). "My agent sent this card. It never saw Grandma's address."
2. 5-15 s: the owner's one-line request and the agent's own script with the labels (`continue-2`).
3. 15-30 s: Eddie's card with Grandma's labels: the 403, and OpenShell's own DENIED line, `engine:middleware ... label_outside_address`, live in the log. Crop the line's policy name: it names an unrelated person's provider. "Nothing was printed."
4. 30-45 s: the owner's second message; Eddie's plain card goes out; the ledger shows one card each (`continue-2/approvals.txt`).
5. 45-65 s: the surprise. The service sends the full address back. With labels only, all 12 addresses landed in the agent's workspace; with the middleware, each reply was cut to five fields.
6. 65-80 s: the cards the agent designed (`video-1`, named as a separate run) and the print-ready deck.
7. 80-95 s: the owner closes ordering on the running sandbox; OpenShell refuses the old label with `credential_endpoint_mismatch`.
8. 95-110 s: the comparison table, the limits in one line, the repository.

- [x] Record the runs live. Mark anything sped up or scripted (19 December, [youtu.be/yV3Sp4D-jkE](https://youtu.be/yV3Sp4D-jkE); recut on 20 December as [youtu.be/gCfTffW1-RQ](https://youtu.be/gCfTffW1-RQ), see below).
- [x] Check every frame for keys, real names and email addresses.

**Recut on 20 December after the fifth review.** The replay was recorded again from the corrected page, where a refused step shows only what OpenShell's 403 body holds. The captions now say what each clip comes from (`continue-2`, `video-1`, `demo.sh` without a model), that the owner's second message was written before the run, and that the cards were ordered from the local print service, not mailed. The first cut stays unlisted, with a pointer to the new one at the top of its description.

## Post

- [x] Use the official template, in English, about 1,500 to 2,200 words.
- [x] Include the results table, the limits, what failed, and the `send_card` comparison.
- [x] Name the OpenShell features that do the work, with concrete friction notes.
- [x] Disclose models, AI assistance, third-party code and fictional data.

**Done when:** someone who has not seen the project can explain it after the first 15 seconds.
