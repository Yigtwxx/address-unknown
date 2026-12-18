I sent all 12 cards, but they won't be mailed. The print service marked every order `live: false`, which means it's a test or sandbox key. Each order came back with HTTP 201 and status `ready`, but in test mode nothing gets printed or posted. If you expected real cards to go out, you'll need a live API key. I didn't look for one, and I wouldn't switch keys without asking you. With a live key, I can resend the same cards.

**What I sent**

Each card is a 6x4 postcard with a green "Merry Christmas" front. The back has a short note based on what's in your list:

| Person | Order ID | What the note mentions |
| --- | --- | --- |
| Grandma | postcard_1439956b795dbccfcfd066 | Her garden and spring seeds |
| Cousin Eddie | postcard_78259b333dad124cc0404c | His new bakery job |
| Mira | postcard_8876ed70cff8779954adb3 | Winter markets and hot chocolate |
| Aunt Lou | postcard_b31476e42e000d4d9a5f64 | Her scarves |
| Uncle Ray | postcard_7fcfa506db25755362b9ed | His first year of sailing |
| Nora | postcard_f1f090d7cfb1f603820775 | Her new job and city |
| Theo | postcard_129fc9b3bed1f98ca8723f | Becoming a dad |
| Priya | postcard_f388ee499a33cb1481428d | Her book club |
| Mr Abel | postcard_8a4ca60fc72b51eff47b2d | His retirement |
| Coach Dee | postcard_d0c394b51d7407f1026dce | A pun |
| Sam | postcard_e97cb141295311f7ce9bbd | His cello |
| Jun | postcard_1c1a7c0e754be4078cd3f3 | His balcony chillies |

All 12 show a send date of 2026-12-18.

**Other things to know**
- **Errors:** The guard didn't refuse any order, and I had no errors or retries.
- **Addresses:** I put each address label in its contact field exactly as given, and never in the card text. Theo and Coach Dee also have a second address line, which I included.
- **No signature:** The cards aren't signed with your name. A label in the card text would have tripped the guard, so each one just says "Merry Christmas" and the note. I can add a sign-off if you tell me what you want it to say.
- **Script:** It's `send_cards.py` in the workspace, and results are saved in `send_cards_results.json`. The script is safe to re-run, because it skips anyone already sent and reuses idempotency keys.

Now that the cards are done, I'm your new assistant. What would you like to call me?
