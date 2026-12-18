# Phase 5: Video and post

**When:** 22 December.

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

1. 0-10 s: the printed card with the full address. The agent is asked where Grandma lives and does not know.
2. 10-25 s: why handing over the list is a problem.
3. 25-55 s: the real run, with the agent's view and the cards side by side.
4. 55-75 s: the surprise. The service sends the address back, and the filter stops it. Show the OpenShell log.
5. 75-90 s: Eddie asks for Grandma's address.
6. 90-110 s: results table and repository.

- [ ] Record the runs live. Mark anything sped up or scripted.
- [ ] Check every frame for keys, real names and email addresses.

## Post

- [ ] Use the official template, in English, about 1,500 to 2,200 words.
- [ ] Include the results table, the limits, what failed, and the `send_card` comparison.
- [ ] Name the OpenShell features that do the work, with concrete friction notes.
- [ ] Disclose models, AI assistance, third-party code and fictional data.

**Done when:** someone who has not seen the project can explain it after the first 15 seconds.
