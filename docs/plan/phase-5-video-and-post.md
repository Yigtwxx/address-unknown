# Phase 5: Video and post

**When:** 22 December.

## Replay page

Each run's `viewer.html` is the page the video records. It replays the run order by order: on the left what the agent had, in the middle the OpenShell boundary, on the right the card that was printed. Three directions were drawn first; the owner chose "the boundary line".

- **Every number comes from the saved run:** the cards, the guard's journal, OpenShell's own log and `score.json`. The second line of the heading says what the agent saw, from the score. The last number counts the agent's files that were searched.
- **Orders and cards are paired only when that is certain.** A reply joins its request by request ID (an older journal without IDs: only the request right before it, and only once). There must be as many orders as cards, the orders must not overlap in time, and each order must have filled as many labels as its card's person and the owner have. Otherwise each card says why it is not paired. Before this, the page paired by creation time, which is given to the second, and a reviewer found 12 of 33 cards matched to the wrong order.
- **A refusal is its own step** in journal order, with OpenShell's DENIED line for it when there is one (same reason, within a second; the policy name is left out because it names an unrelated person). It shows the label that was refused, whose it is and the field it was in. These come from a new detail in the guard's refusal line, `recipient= label= label_of= field=`: names from the configuration, never text from the body. A journal from before this change says the detail is not in it.
- **The agent's side is searched for address values,** and a hit refuses the page: everything shown on the left, the journal lines, and every file the agent left behind, shown or not.
- **The card** is the print service's own two sides in frames without rights, turned over by hand or by the player. The back now has a stamp, a "TEST" postmark with the order's date, and ruled address lines; the address block covers the right 45 % instead of 50 %. The agent's markup is now laid out on the card itself, with no margin; before, a front set to the full height shrank to a band at the top. On the page only, the printed recipient lines are marked, since they were written outside the sandbox.
- The page has no network access (`default-src 'none'`), its one script is allowed by hash, and the two typefaces (Inter and JetBrains Mono, both OFL 1.1, licences in `src/address_unknown/assets/fonts/`) are embedded.

## Video, about 110 seconds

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
