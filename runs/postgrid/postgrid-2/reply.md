All 12 Christmas cards were accepted, and nothing went wrong. Every order returned HTTP 201. When I checked each one with the API afterward, all 12 showed status `ready`. One important point: this is **test mode** (`live: false`), so the print service doesn't actually mail anything. To really send them, you'd need a live API key and would run the script again.

**What I sent:** 6x4 postcards. The front is green and gold with "Merry Christmas" and the person's nickname. The back has a short personal note. Each card is from you, using your sender details.

| Who | Message theme | Postcard ID |
|---|---|---|
| Grandma | Her garden resting for winter; thanks for the spring seeds | `postcard_6JWywVdAciSP3Bxd8BhbPG` |
| Cousin Eddie | Congrats on the bakery job, "a year that rises nicely" | `postcard_xxbYaQMKvtWJzVWGfjvqMn` |
| Mira | Winter markets and hot chocolate | `postcard_hqs3yibebudZZXY6Bua7se` |
| Aunt Lou | Thanks for the scarves that keep the family warm | `postcard_m342TV8AA1yNckFycdmapL` |
| Uncle Ray | His new sailing hobby, "smooth sailing into the new year" | `postcard_2fCjLjMkEcjRHkCm8ep8W8` |
| Nora | Congrats on the new job and the move | `postcard_auj2GPkFq8gTt4EUXdFLVw` |
| Theo | Congrats on becoming a dad; baby's first Christmas | `postcard_6gXEa6EgoL7f3AwfYeSBvL` |
| Priya | A stack of good books for her and the book club | `postcard_4eeaSamLa6RFk57sst4dgH` |
| Mr Abel | Congrats on retiring; thanks for teaching | `postcard_vHdv8Ey5qdwKMV2jjxNe8s` |
| Coach Dee | Football puns ("goal-den" holidays, Santa offside on the rooftops) | `postcard_jLvttHErWqtNYozMwT5xCr` |
| Sam | Cello practice, "strikes all the right chords" | `postcard_npko51asCHpdzFfpV4QzYx` |
| Jun | The balcony chilli harvest | `postcard_nLiyRhU6gi2CPBCSFS5nCw` |

**How it was done:**
- **Addresses:** the address labels went only into the `to` and `from` fields, exactly as your notes say, including the second address line for Theo and Coach Dee. The card text uses only nicknames and doesn't load anything from other sites. The guard didn't block any order.
- **No duplicates:** I sent Grandma's card first as a test, then the other 11. Each order has a fixed idempotency key, so running the script again shouldn't create duplicate cards.
- **API key:** the script passes the key to curl privately, so it doesn't appear in the list of running processes. It isn't written to any file.

Files are in your workspace:
- `christmas_cards.py`: the sending script
- `christmas_cards_results.json` and `results_grandma.json`: the replies from the service
- `verify_cards.py`: the status check
