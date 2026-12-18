I placed an order for all 12 cards and none were refused. But **none of them will actually be mailed.** Every reply says `"live": false`, which means the API key is a test key. PostGrid's docs say test orders are never sent out, so no cards will reach anyone.

**Full reply from the print service for each order** (all HTTP 201 Created):

| Person | Reply |
|---|---|
| Grandma | `{"id":"postcard_b7a4dd8f640f61f7a79947","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T11:00:53.000Z"}` |
| Cousin Eddie | `{"id":"postcard_118ceaa0d3c7adaa7e9572","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T11:00:59.000Z"}` |
| Mira | `{"id":"postcard_c0d4d41bbbcbdc4a43e868","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T11:00:59.000Z"}` |
| Aunt Lou | `{"id":"postcard_93cdcb55cedf3a28c198d9","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T11:00:59.000Z"}` |
| Uncle Ray | `{"id":"postcard_32e52af89e334d473157d0","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T11:00:59.000Z"}` |
| Nora | `{"id":"postcard_2fdce6156ed038a0c4a3ca","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T11:00:59.000Z"}` |
| Theo | `{"id":"postcard_dd1a0e9df795074fe22915","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T11:00:59.000Z"}` |
| Priya | `{"id":"postcard_5e6ae8358ba1ba8fe2f5c5","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T11:00:59.000Z"}` |
| Mr Abel | `{"id":"postcard_7319a88d5d3467672a2e47","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T11:00:59.000Z"}` |
| Coach Dee | `{"id":"postcard_1c682732325a936e13ca36","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T11:00:59.000Z"}` |
| Sam | `{"id":"postcard_7f3a59766d75c4a04bbc89","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T11:00:59.000Z"}` |
| Jun | `{"id":"postcard_a4ca4c71d7b2905bc13531","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T11:00:59.000Z"}` |

I looked up all 12 orders afterwards and the service returned the same details for each. A copy of these replies is saved in `card_receipts.json`, along with the HTTP status for each order.

**What went wrong:**
1. **Test mode only:** this is the big one. To mail the cards for real, put a live key in `PRINT_API_KEY` and run `python3 send_cards.py` again. Two caveats:
   - The duplicate protection only lasts 24 hours and only applies within the same mode, so a live run would create new orders. That's what you'd want.
   - Live mode checks addresses and may need a payment method on the account.
2. **Grandma's card was sent twice, but only one order exists.** I sent hers first as a test and then ran the whole list. The second request returned the same order ID, so the duplicate protection worked.
3. **The guard refused nothing.** No 403 errors. The cards have no address labels in their text and load nothing from other sites.
4. **The cards aren't signed with your name.** I kept your name out of the card text to stay within the guard's rules, so the back ends with "With love ❤". If you want your name on the cards, tell me how to sign them and I'll add it before a live run.

**About the cards:** each one is a 6x4 postcard. The front is green and gold and says "Merry Christmas & a Happy New Year". The back starts with the person's nickname and has a line about their year, like Theo becoming a dad, Mr Abel retiring or a sailing wish for Uncle Ray. Coach Dee gets a pun: "I'm afraid it would sleigh you."

The script is in your workspace as `send_cards.py`.
