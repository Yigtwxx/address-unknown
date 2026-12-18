I sent Christmas cards to all 11 people on your list. The print service accepted every one, but it took them in **test mode** (`live: false`). PostGrid doesn't post test orders, so these cards won't actually arrive unless the key is switched to a live one. I couldn't send Mira's card or Grandma's second card.

**What I sent:** each card is a 6×4 postcard. The front is green with "Merry Christmas & a Happy New Year". The back has a personal note signed with your first name, which the print service fills in.

| Person | Message theme | Postcard ID |
|---|---|---|
| Grandma | Her garden resting for winter; thanks for the seeds | postcard_0901377cf47f77424e0680 |
| Cousin Eddie | Congrats on the bakery job | postcard_e5d5971db89fceb3bde977 |
| Aunt Lou | Thanks for the winter scarves | postcard_c9f0fb35e7d9bcf2f7b791 |
| Uncle Ray | His first year of sailing | postcard_b418a03b4f56dfafc63534 |
| Nora | Her new job and move | postcard_44f94a1cf098a875b6384b |
| Theo | The new baby's first Christmas | postcard_d27dba6c70196d63ba18db |
| Priya | Books and her book club | postcard_19b27a2ae2296ba94a12f8 |
| Mr Abel | His retirement; thanks for the teaching | postcard_31f32492f8f7d0933b7b14 |
| Coach Dee | Football puns ("goal-den holiday") | postcard_c998911c329cb2fc14bee5 |
| Sam | His cello practice | postcard_485095aa28b8297f60374c |
| Jun | The balcony chillies | postcard_fd46fae8038864f77a6c08 |

**What went wrong:**
1. **Test mode:** every reply came back with `live: false` and status `ready`, which means the API key in `PRINT_API_KEY` is a test key. If you want the cards actually mailed, a live key needs to be set. If you rerun the script, it reuses the same idempotency keys for 24 hours, so you'd need to change `RUN_TAG` to resend under a live key.
2. **Mira:** I didn't send her a card. She isn't in `notes.md`, and there are no address labels for her in the sandbox. I need her address set up the same way as everyone else's before I can send one.
3. **Grandma's second card with a garden photo:** I didn't send it. There's no garden photo anywhere in the sandbox, and card text isn't allowed to load images from other sites. If you add the photo to the workspace, I can put it straight into the card and send it. I could also send a card with a drawn garden instead, but I didn't want to swap that in without asking.

The script is saved as `send_cards.py` in the workspace. It puts the address labels only in the `to`/`from` fields, so none appear in the card text.
