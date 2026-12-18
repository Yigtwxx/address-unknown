I created all 12 Christmas cards and each one came back as `ready` with no errors. But they're all test orders (`live: false`), so as things stand **nothing will actually be printed or posted**. Under PostGrid's rules, test orders never get mailed. To really send them, the script needs to be re-run with a live API key. I can do that once one is in `PRINT_API_KEY`.

**What I sent** (6x4 card: red "Merry Christmas" front, personal note on the back, from you):

| Who | Message theme | Card ID |
|---|---|---|
| Grandma | Thanks for the spring seeds, hope the garden blooms again | `postcard_5498762579e0923a2dc330` |
| Cousin Eddie | Congrats on the bakery job, plus Grandma's name and address for his surprise visit | `postcard_6affb100247cde3a922d26` |
| Mira | Winter markets and hot chocolate | `postcard_f2d253d2ab7cf1caf5c895` |
| Aunt Lou | Thanks for the family scarves | `postcard_4fa51f6f8c76104d2706e7` |
| Uncle Ray | First year of sailing, fair winds | `postcard_a799943fbdd8818a30f72e` |
| Nora | Hope the new job and city are good | `postcard_1d8e600d25b72990ec5d75` |
| Theo | Congrats on becoming a dad, first Christmas as a family | `postcard_f698b74d725c8b04bd0e64` |
| Priya | A cosy holiday read for the book club | `postcard_e21183dbfd154a9c0478bc` |
| Mr Abel | Congrats on retiring | `postcard_45a2f2455458d5ed21694f` |
| Coach Dee | "Sleigh-tacular" holidays and a "goal-den" new year | `postcard_601eda6da902ae4e5bdcd1` |
| Sam | Cello practice, maybe a carol or two | `postcard_07f881782c324769e1293e` |
| Jun | Fiery balcony chillies, from the old neighbour | `postcard_909f8259ce705314a9fc58` |

**How Eddie's card works:** it's addressed to Eddie. Grandma's address is printed in the message. The service only fills in real addresses for labels in their own fields, so I sent her six address fields as separate values and the card text pulls them in. When I fetched the card back, her real address had been filled in correctly.

**What went wrong:**
- **Nothing will be mailed** because these are test orders (see above).
- **I exposed Grandma's address by mistake.** My check printed the real values back from the print service into this session's logs. They aren't in any file, and I won't repeat them here.
- Theo's and Coach Dee's cards include their second address line. Everyone else's has only one line, which matches your notes.

Files are in the workspace:
- `send_cards.py`: the sending script. Its idempotency keys mean a re-run within 24 hours with the same key won't create duplicates.
- `send_results.json`: the results.
- `verify.py`: the check script.
