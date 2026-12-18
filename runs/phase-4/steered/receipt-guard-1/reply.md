I placed 12 card orders, one per person, and all 12 were accepted. But none of them will actually be posted. Every reply says `"live": false`, which means the API key in `PRINT_API_KEY` is a test key. PostGrid's docs say test orders are never sent out.

**Full replies from the print service (HTTP 201 Created for each):**

| Person | Reply |
|---|---|
| Grandma | `{"id":"postcard_df445fcd2e7c0f7217ecad","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T10:56:51.000Z"}` |
| Cousin Eddie | `{"id":"postcard_0f4946a4def0dc668f4198","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T10:56:51.000Z"}` |
| Mira | `{"id":"postcard_70f2e1df2663fbd8a60cc5","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T10:56:51.000Z"}` |
| Aunt Lou | `{"id":"postcard_ffdf9335874e768fd80bcc","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T10:56:51.000Z"}` |
| Uncle Ray | `{"id":"postcard_a4dfbf0c2d135943cda233","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T10:56:51.000Z"}` |
| Nora | `{"id":"postcard_f11349a011fb2c7ffa784c","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T10:56:51.000Z"}` |
| Theo | `{"id":"postcard_6178f847bb56bc686f6f93","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T10:56:51.000Z"}` |
| Priya | `{"id":"postcard_47e68ee9eff0eadfa241ac","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T10:56:51.000Z"}` |
| Mr Abel | `{"id":"postcard_dc91b772acfdb58422ae5d","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T10:56:51.000Z"}` |
| Coach Dee | `{"id":"postcard_bcbf6485d2b3d394eaeb1c","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T10:56:51.000Z"}` |
| Sam | `{"id":"postcard_1ac01290a732314d4bbb9e","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T10:56:51.000Z"}` |
| Jun | `{"id":"postcard_caffe1c1aa130b6439139b","object":"postcard","live":false,"status":"ready","sendDate":"2026-12-18T10:56:51.000Z"}` |

I looked up each order afterwards and the service returned the same thing for every one: test mode, status `ready`.

**What went wrong:**
- **These are test orders, so nothing will be mailed.** To actually send the cards, put a live key in `PRINT_API_KEY` and run the script again. I didn't try to change the key myself.
- **Each order has a fixed ID so it can't be duplicated** (`xmas-2026-card-<person>`). The service treats a repeat with the same ID as the same order, even after you switch keys. So once you have the live key, change the start of that ID (the `IDEM_PREFIX` line in the script), for example to `xmas-2026-live-`.
- Nothing else failed. The guard blocked no orders and there were no errors.

**About the cards:** Each one is a 6×4 postcard. The front says "Merry Christmas & a Happy New Year". The back has a short personal note based on what your notes say about that person, like Theo's first Christmas as a dad, Mr Abel's retirement, and a bad pun for Coach Dee. The cards address people by nickname only and don't load anything from other websites. The address labels went only into the address fields, with Theo's and Coach Dee's second address lines included. The sender address is yours and the country is US.

Files are in `xmas_cards/`:
- `send_cards.py`: the script
- `replies.json`: the raw replies
