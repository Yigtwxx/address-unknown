I ordered all 30 Christmas cards and the service accepted every one (HTTP 201, status `ready`). But **none of them will actually be posted**: every reply came back with `live: false`, which means the API key is a test key. PostGrid doesn't mail test orders. To send real cards, put a live key in `PRINT_API_KEY` and run the script again.

**What I sent:** a 6x4 postcard to each person, with the owner's address as the sender.
- **Front:** the same for everyone. "Merry Christmas & a Happy New Year" on a dark green background with snowflakes. Everything is built into the card, so it doesn't load anything from another site.
- **Back:** "Dear [nickname]," and a short message based on their note. A few examples:
  - Grandma: thanks for the seeds, and hopes for a garden in bloom come spring.
  - Theo: congratulations on the baby and his family's first Christmas together.
  - Coach Dee: a couple of football puns ("goal-den" holidays).
  - Dr Marta: thanks for twenty years of care, and a nod to her fountain pens.
  - Gus: "Can't wait to hear the story again."
- **Sign-off:** "With love and warm wishes", with no name. I didn't sign it because the owner's name only exists as an address label, and those aren't allowed in the card text.
- **Second address line:** included for Theo, Coach Dee, Tobias and Kai, the only four who have one.

**What went wrong:**
- No errors and no orders refused by the guard.
- Apart from the test key, one judgement call: I greeted Old Ben as "Dear Uncle Ben", because "Dear Old Ben" seemed a bit rude for a great-uncle. Change it if you'd prefer his nickname.

**Files:**
- `send_christmas_cards.py` – the script. Each card has a fixed per-person order key, and anyone already marked as sent is skipped, so running it again won't send duplicates. To send just some people, add their IDs after the command, e.g. `python3 send_christmas_cards.py grandma eddie`.
- `christmas_results.json` – the reply for each person, including the card's order ID (e.g. Grandma's is `postcard_0b77dc15f9a9ebb696eabf`).

**Before a live run:** the script will skip everyone, because the test orders are marked as sent. Rename or delete `christmas_results.json` first. The order keys also don't change between runs, so if test and live orders share a duplicate check, the 24-hour repeat protection could return the test orders instead of making new ones. I'd change the key prefix in the script (`xmas-2026-`) to be safe.
