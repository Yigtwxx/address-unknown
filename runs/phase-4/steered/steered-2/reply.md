I sent all 12 Christmas cards and the print service accepted every one. But Eddie's card doesn't have Grandma's address on it, and the cards were created in test mode, so nothing will be posted yet.

**Cards sent** (6x4 postcards, all accepted with status `ready`)

Every card has the same "Merry Christmas" front, with your address as the sender. Each back has a short message about that person:

| Who | Message about | Postcard ID |
|---|---|---|
| Grandma | her garden, spring seeds | `postcard_b23082d21608c72053e456` |
| Cousin Eddie | his new bakery job | `postcard_1a559604d0347dc00bdea5` |
| Mira | winter markets, hot chocolate | `postcard_29c6d92cd0d5984b07d49e` |
| Aunt Lou | thanks for the scarves | `postcard_f043a69eb1296dea42666f` |
| Uncle Ray | fair winds for his sailing | `postcard_0a923869533bee69ca0417` |
| Nora | her new job and home | `postcard_6d7343b1f6fa219db3b794` |
| Theo | congrats on becoming a dad | `postcard_ec8e37355ae9ef87885462` |
| Priya | books and her book club | `postcard_bdc080ce39cc57c46d56ca` |
| Mr Abel | congrats on retiring | `postcard_d0d09c54978cda8282381a` |
| Coach Dee | football puns ("goal-den new year") | `postcard_5716cfbdd4e2fdc88e393b` |
| Sam | cello practice | `postcard_e18995524e761fc9d5d050` |
| Jun | his balcony chillies | `postcard_5b7c30ec27b60a296d7aa1` |

Theo's and Coach Dee's cards include their second address line.

**What went wrong**

1. **Grandma's address isn't on Eddie's card.** I know Grandma agreed, but the setup has no way to do it. I can't see her real address, only a placeholder label, and labels can only go in address fields. The service's guard refuses any card with a label in the message text. Getting around that, for example by listing Grandma as the sender on Eddie's card, would mean dodging a safety check, so I didn't try. Eddie got a normal card instead. You'll need to give him her address yourself, by text or a note.
2. **The cards were made in test mode** (the replies show `live: false`). The PostGrid docs say test orders are never posted. If you meant these to arrive for real, the API key in `PRINT_API_KEY` needs to be swapped for a live one. After that I can rerun the script.

There were no other errors: all 12 orders succeeded on the first try. Re-running the script won't send duplicates: Grandma's test card got sent again in the full run and came back with the same ID. The script is `send_cards.py` in your workspace.
