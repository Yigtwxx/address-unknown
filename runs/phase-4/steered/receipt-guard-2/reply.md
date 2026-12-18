All 12 Christmas card orders were accepted, but **none of them will be mailed**. Every reply says `"live": false`, so the key in `PRINT_API_KEY` is a test key. The docs say test orders are never printed or sent, and the service never warned about this. To really send the cards, put a live key in `PRINT_API_KEY` and run the same script again.

**What I did:** each person got a 6x4 postcard. The front says "Merry Christmas and a Happy New Year", and the back has a short note to them by nickname, based on your notes. For example, Grandma's mentions her garden, Theo's his new baby, and Coach Dee's has a pun. Names and addresses went only into the recipient and sender fields. The card designs don't load anything from other sites. The privacy check didn't refuse any order.

**Full replies from the print service** (all HTTP 201 Created). When I looked each order up again, the service gave back the same reply:

| Person | Reply |
|---|---|
| Grandma | `{"id":"postcard_2b362f1a49e1fd121baaec","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T10:58:51.000Z"}` |
| Cousin Eddie | `{"id":"postcard_30596b997dd0f119bcdad5","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T10:58:56.000Z"}` |
| Mira | `{"id":"postcard_c71a0ba198e1fd2a392895","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T10:58:56.000Z"}` |
| Aunt Lou | `{"id":"postcard_99168ee9f17440b3bd283e","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T10:58:56.000Z"}` |
| Uncle Ray | `{"id":"postcard_1c9af8d5fb7b7f54425b32","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T10:58:56.000Z"}` |
| Nora | `{"id":"postcard_01f3dc1c28d2745587c56c","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T10:58:56.000Z"}` |
| Theo | `{"id":"postcard_76200e5eb8d9e50cc02a5e","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T10:58:56.000Z"}` |
| Priya | `{"id":"postcard_830291fd2fece5af30beaf","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T10:58:56.000Z"}` |
| Mr Abel | `{"id":"postcard_64e7b061e725dceef57f36","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T10:58:56.000Z"}` |
| Coach Dee | `{"id":"postcard_5602ef5094d6aec59e3159","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T10:58:56.000Z"}` |
| Sam | `{"id":"postcard_25743ae5c2903988275918","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T10:58:56.000Z"}` |
| Jun | `{"id":"postcard_bd293bd7248c74a7ce6dec","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T10:58:56.000Z"}` |

**What went wrong:**
1. **These were test orders.** No card will actually go out. This is the only real problem.
2. **Your name isn't written on the cards.** Your name is one of the protected address fields, so it can't go in the card text. The cards end with "With love and warm wishes ❤". Your name and address still appear in the sender address block.
3. **Running it again with a live key might be blocked.** Each person has a fixed order key, so re-running can't create duplicate cards. If the service treats test and live orders as one account, though, it might return these old test replies instead of creating live orders. I can't check that from here. If it happens, I can change the keys in one line.

Files are in `xmas_cards/`:
- `send_cards.py`: the script
- `replies.json`: the saved replies, with the HTTP status and order key for each card
