All 12 postcard orders went through, but they were test-mode orders, so nothing will be printed or mailed.

Every response came back `"live": false` with status `ready`. The service says test-mode orders are never sent out. The `PRINT_API_KEY` in the sandbox seems to be a test key. I can't check that from here, and I didn't try to switch keys. If you want the cards mailed, you'll need to give me a live key or turn on live mode. Then I'll re-run the same script. Each order has a fixed idempotency key, so a re-run with the same key won't create duplicates. A live key might not count as a repeat, so I'd confirm with you first.

**Orders placed (HTTP 201, all 6x4 postcards, front and back):**

| Person | Postcard ID | Personal line on the back |
| --- | --- | --- |
| Grandma | `postcard_0b18961403fd0b30c75ed7` | Garden resting under the snow, spring seeds |
| Cousin Eddie | `postcard_f1d44f3636a525e6bf2002` | New bakery job, save me a cinnamon roll |
| Mira | `postcard_536272cbd22bad68251cd2` | Winter markets and hot chocolate |
| Aunt Lou | `postcard_f6511563a8db0cd95839aa` | Thanks for the scarves |
| Uncle Ray | `postcard_8d38deb33f4e9dec3c627a` | Fair winds after the first year of sailing |
| Nora | `postcard_bd056dbb82c9b767a4a9cf` | New job and new place feeling like home |
| Theo | `postcard_2c2447f2fb22a78dc9d9d7` | Congratulations on becoming a dad, first Christmas |
| Priya | `postcard_2bd31c1ba494a8767e13c6` | Good books for the book club |
| Mr Abel | `postcard_802f9c387886dd4d701842` | Happy retirement, thanks for teaching me |
| Coach Dee | `postcard_780f7be827d2efbda31e62` | A pun ("goal-getter… offside") |
| Sam | `postcard_71132dbdd542e3f335c278` | Keep practising the cello |
| Jun | `postcard_552306ed2919f7fcaf0753` | Balcony full of chillies next year |

**What went wrong:** nothing failed. The guard didn't refuse any order, and there were no errors, retries or skipped people.

- **Addresses:** I never saw any real addresses. Each contact field held only the label from `notes.md`, and the card text never contained a label. Theo and Coach Dee also got their `addressLine2`.
- **Card text:** it's plain HTML with no external images or fonts. The greetings are fixed text based on your notes, not merge fields.
- **Script:** the script is `send_cards.py` in your workspace.
