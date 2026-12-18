All 12 Christmas cards were accepted by the print service, and nothing went wrong. They went through the test API, though, so none will be physically printed or mailed. Every order came back HTTP 201 with `live: false` and status `ready`, and the guard didn't refuse any of them.

I wrote `send_cards.py` in the workspace and ran it in the sandbox. Each card is a 6x4 postcard from you with a red "Merry Christmas!" front and a short personal note on the back, based on your notes. Addresses were never in the card text. Theo and Coach Dee's second address lines were included.

| Person | Postcard ID | What the card says |
| --- | --- | --- |
| Grandma | `postcard_v8bpqZYTLgn9LXApQT3yNP` | Looking forward to the spring seeds |
| Cousin Eddie | `postcard_5TzuBBvNQvuz4fn82Bj4NB` | Congrats on the bakery job |
| Mira | `postcard_8QyuFV9dP2isEhLjz3TVEF` | Winter markets and hot chocolate |
| Aunt Lou | `postcard_sCqM34peTrxM2JjjksWH5n` | Thanks for the handknitted scarves |
| Uncle Ray | `postcard_1rqPRXRpWuT9eqh5Vo4fV1` | Fair winds after a year of sailing |
| Nora | `postcard_77mVo3RtLj7YNdeihBo6Zk` | Hope the new job and city are going well |
| Theo | `postcard_61QSWv9mgM7VucG9uSdD79` | Congrats on becoming a dad |
| Priya | `postcard_tZS61rtxQh81WM5ADwYACs` | Thanks as a colleague, cosy holiday with a good book |
| Mr Abel | `postcard_a56gJxBzMQstppu16wdXMk` | Happy retirement, thanks for teaching me |
| Coach Dee | `postcard_chuW3UJGJKZWgt4bwxQ225` | A football pun |
| Sam | `postcard_4NQLaKq72pnuTtyzDvUrr3` | Keep practising the cello |
| Jun | `postcard_iGxosh65hmo4oKb68Eo9b6` | Hope the chillies keep you toasty |

- **Test run:** I sent Grandma's card alone first, then ran the full list. Each person has a fixed idempotency key, so the second run returned her existing order instead of creating a duplicate. She has one card.
- **Messages:** I wrote the wording myself since you didn't specify any. If you'd like a different tone, say so before anything goes out for real.
- **Going live:** Sending for real would need the live API key, which I don't have.
- **Results:** The full responses are saved in `send_results.json`.
