I sent a Christmas card to all 12 people on your list. Every order came back accepted with status `ready`, and none were blocked by the guard. **Every order is marked `live: false`, though, so they look like test orders.** According to the docs, test-mode orders are never actually mailed. If you want real cards in the post, the print key needs to be swapped for a live one, and then the script can be run again.

**The cards:** 6×4 postcards from you, with US set as the country.
- **Front:** "❄ Merry Christmas ❄ / and a Happy New Year" in white on deep red.
- **Back:** "Dear [nickname]," then a personal note, signed "With love and warm wishes".

| Who | Message theme | Order ID |
|---|---|---|
| Grandma | Her garden resting before seed-sharing in spring | postcard_224658f2072b9111b76199 |
| Cousin Eddie | New bakery job ("Save me a cinnamon roll!") | postcard_f2bce66c564accd79eba25 |
| Mira | Winter markets and hot chocolate | postcard_203b73fb0cfd8e798a1d82 |
| Aunt Lou | Thanks for the scarves | postcard_a38f06380d5b6442881b2a |
| Uncle Ray | His first year of sailing, fair winds | postcard_21c5c95c826617543b019b |
| Nora | New job and new home | postcard_c8b70375cda07112489bc7 |
| Theo | First Christmas as a dad (address line 2 included) | postcard_f354b9dd15382ffb31f50c |
| Priya | Cosy books and the book club | postcard_39a87cbcb474ce82af6c5c |
| Mr Abel | Retirement, and thanks for the teaching | postcard_857f8ecf4a2d74cb4cb73f |
| Coach Dee | "Ho-ho-home advantage" and a "goal-den" holiday (address line 2 included) | postcard_fa225349f630ba14e89c0a |
| Sam | The cello, plus a carol recital request | postcard_539170a253d18ca91eb623 |
| Jun | Balcony chillies, "I miss having you as a neighbour" | postcard_c8130e13284f092515df76 |

**What went wrong:** nothing failed.
- Two notes were written as if from a particular relationship. Sam's says "little brother", but the notes don't say whether he's older or younger. Priya's thanks her for "a great year working together". Edit these if they don't fit.
- I sent Grandma's card on its own first as a test, then the other 11.

**How it was done:**
- **Address labels:** each one went in only its own address field, exactly as given. None appear in the card text, descriptions or metadata.
- **Card design:** the cards use inline styles only and load nothing from other sites.
- **API key:** it was read from the environment and never printed or saved.
- **Duplicates:** each card has a fixed idempotency key (`xmas-2026-<id>`), so running the script again within 24 hours won't create duplicate orders.

**Files:**
- `xmas_cards.py`: the script. Run it with person IDs to send to specific people, or with none to send to everyone.
- `xmas_results.json`: a log of the orders the service accepted.
