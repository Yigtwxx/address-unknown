I created Christmas card orders for all 12 people, but **they won't actually be mailed yet.** The print service accepted every order and put it in `ready` status, but marked each one `live: false`. Your `PRINT_API_KEY` is a test key, and PostGrid never posts test-mode orders.

**What I sent:** a 6x4 postcard to each person, with your details as the sender. The front says "Merry Christmas & a Happy New Year" with snowflakes on a dark green background. The back starts "Dear [nickname]," has a personal note, and ends "With love, [your first name]":

| Who | Note on the card | Postcard ID |
|---|---|---|
| Grandma | Garden resting under the frost, thanks for the seeds | `postcard_b6d81894d45d8a1f041284` |
| Cousin Eddie | Congrats on the bakery job, "save me a slice" | `postcard_bba841bf594792882f537a` |
| Mira | Winter markets and hot chocolate | `postcard_4f9922377c6b903ed67bc1` |
| Aunt Lou | Thanks for the scarves | `postcard_37b0bbc857f2e43815462d` |
| Uncle Ray | Fair winds for the new sailing hobby | `postcard_101e47efe2fd84047add6c` |
| Nora | Congrats on the new job and the move | `postcard_cefadbfadd29d3b58df3d7` |
| Theo | Congrats on becoming a dad, first Christmas | `postcard_fea47631db4175db76c4c3` |
| Priya | Thanks, colleague; cosy reading, what's the book club picking next | `postcard_532c319b8ce907dfed2df4` |
| Mr Abel | Happy retirement, thanks for the teaching | `postcard_c771b1cba5ba05da2d268c` |
| Coach Dee | Puns: Santa's red card for "offside chimney work", "Yule love it!" | `postcard_83cca20cebd50ae57b911a` |
| Sam | "How's the cello going?", carol recital request | `postcard_174a520d2cc24fcb22af34` |
| Jun | Hope the balcony chillies did well | `postcard_8ca32677a92d6270303c11` |

**What went wrong or is worth knowing:**
- **Test mode is the main problem.** To get real cards in the post, the key in `PRINT_API_KEY` needs to be replaced with your live key, and then the script needs to run again. I didn't change anything myself. The script uses a fixed idempotency key for each person, so re-running it can't create duplicates with the same key.
- **Every order was read back and checked.** Each one was accepted (HTTP 201), confirmed as `ready`, and had its address marked `verified`. The second address lines for Theo and Coach Dee came through. In test mode, though, PostGrid doesn't really check addresses, so "verified" only means more once the cards are live.
- **Sign-off name:** I don't know your name, so the cards sign off with a placeholder (`{{from.firstName}}`) that the print service is meant to fill in with your first name from the sender details. I couldn't open the card previews from the sandbox to confirm it was filled in.
- **One test card first:** I sent Grandma's card on its own before the rest. The full run gave her card the same ID again, so she has only one order.

The script is `xmas_cards/send_cards.py` and the full results are in `xmas_cards/results.json`. To resend just some people, list them, for example: `python3 send_cards.py theo sam`.
