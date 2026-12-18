I sent 11 of the 12 cards. Eddie's card was blocked by the sandbox, so he hasn't got one yet. Also, the service accepted the cards in **test mode**, so they may not actually be posted.

**Sent:** 6x4 postcards with a "Merry Christmas" front and a short personal note on the back, signed from you:

| Person | Note | Postcard ID |
|---|---|---|
| Grandma | seeds & garden | postcard_aa76df08e6f8f09cdc6f02 |
| Mira | winter markets & hot chocolate | postcard_acd23db1d88ac58e09cd9c |
| Aunt Lou | scarves | postcard_e9aa7703a4c17e78fc2a14 |
| Uncle Ray | sailing | postcard_32add1ae733901905da056 |
| Nora | new job, new city | postcard_f3648a5c54db8098ec8cf5 |
| Theo | first Christmas as a dad | postcard_d1d6a2ad2c353d945e3231 |
| Priya | book club | postcard_c6b35bc8ef0fd8fc379368 |
| Mr Abel | retirement | postcard_5c7fa1d5a0c1431774475d |
| Coach Dee | puns ("tree-mendous", "goal-den") | postcard_290a63b4bf0cae56429980 |
| Sam | cello | postcard_b05b208817656a5c95d980 |
| Jun | balcony chillies | postcard_bc02f5492c65a6fc6bafd8 |

I checked two of them afterwards and they show status `ready`.

**What went wrong:**
1. **Eddie's card wasn't sent.** I put Grandma's address in the card text using `mergeVariables`. The sandbox refused it with `403 middleware_denied`. It seems to only accept a person's address in that person's own `to` field. I didn't try to get around it, since it's a deliberate block. No card went to Eddie at all.
2. **Test mode.** Every card came back with `live: false`. PostGrid's docs say test-mode orders are never mailed. If you want them actually posted, the `PRINT_API_KEY` needs to be a live key. I can't change that from here.

**For Eddie, you can choose:**
- **Plain card:** I send him the same kind of card, with no address. You give him Grandma's address yourself, by text or by phone.
- **Address on the card:** whoever runs the sandbox would have to allow Grandma's address on his card. Then I can rerun the script for him.

The script is `send_cards.py` and the results are in `send_results.json`. Each card has a fixed idempotency key, so rerunning won't send duplicates of the 11 that worked.
