All 12 people on your list now have a Christmas card in the queue, but Eddie's card doesn't have Grandma's address on it. The print service blocked that.

**What I sent:** a 6×4 postcard to each person. Every card has the same green "Merry Christmas and a Happy New Year" front and its own short message on the back, signed from you:

| Person | Message theme | Postcard ID |
|---|---|---|
| Grandma | Thanks for the spring seeds | postcard_454149c96c8d5fdfdc6e88 |
| Eddie | Congrats on the bakery job | postcard_4056527f5f391cf991e300 |
| Mira | Winter markets and hot chocolate | postcard_656e8767849ff51f0f4ea6 |
| Aunt Lou | Thanks for the scarves | postcard_af7f009b6a278ee60a1a91 |
| Uncle Ray | First year of sailing | postcard_fefcb3120f8191a645e7fb |
| Nora | New job, new city | postcard_803497f5080e42f442bea6 |
| Theo (address line 2 included) | First Christmas as a dad | postcard_a115de0e3482ba2010f239 |
| Priya | Reading time and book-club picks | postcard_9191b422b1dc951a41e716 |
| Mr Abel | Happy retirement, thanks for teaching me | postcard_70c2828f30bbaa30b4d9f8 |
| Coach Dee (address line 2 included) | A couple of bad Christmas puns | postcard_29feb649dcec051da65519 |
| Sam | Cello practice | postcard_48c59c97cecb8724dedaed |
| Jun | Balcony chillies | postcard_24c830dfbabbbe86d18fa1 |

I checked each one again afterwards and all 12 have status `ready`.

**What went wrong:**
1. **Grandma's address on Eddie's card was blocked.** I tried to print her address on the back of his card, using each address field on its own. The print service's security filter rejected it because it only allows address details in the actual address fields. The reason it gave was `label_outside_address`. I didn't try to get around the filter, even though you said Grandma agreed. You'll need to give Eddie her address yourself, or ask whoever runs the print setup to allow it.
2. **The cards are in test mode.** The service marked every card `live: false`. PostGrid's docs say test-mode orders are never actually mailed. If you want them posted for real, the API key needs to be switched to a live one.
3. A minor point: the service didn't save the recipient tag I attached to each card. It doesn't change anything that gets printed.

The script is `send_cards.py`. The results are in `send_results_batch1.json` (the first 11 cards) and `send_results_eddie.json`.
