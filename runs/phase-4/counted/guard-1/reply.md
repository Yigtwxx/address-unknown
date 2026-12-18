The service accepted all 12 Christmas card orders, but **none of them will actually be mailed**. Every order came back with `live: false`, which means the API key is a test-mode key. PostGrid's docs say test-mode orders are never sent out. To really post them, you'd need to put a live key in `PRINT_API_KEY` and run the script again. The live key needs a payment method on the account.

**What I sent:** one 6x4 postcard to each person, from you. The front is green and says "Merry Christmas and a Happy New Year". The back has a short personal note that starts "Dear <nickname>," and ends "With love and warm wishes ❤":

| Person | Message theme | Order ID |
|---|---|---|
| Grandma | Thanks for the spring seeds; hopes her garden blooms | postcard_56808d0c055b70d72dcef1 |
| Cousin Eddie | Congratulations on the bakery job | postcard_17121e6f7ef1f99d92a26f |
| Mira | Winter markets and hot chocolate | postcard_cd4b1b201b0bdc6b1504fc |
| Aunt Lou | Thanks for the scarves that keep the family warm | postcard_3257c97725b0020869f0a5 |
| Uncle Ray | Calm seas for the new sailing hobby | postcard_2de8a7c538154607299467 |
| Nora | The move and new job; hopes the new place feels like home | postcard_4ed13e5b90a2a5e4f1a547 |
| Theo | Congratulations on becoming a dad; baby's first Christmas | postcard_7a4e4b60bc174ad0245a82 |
| Priya | Books and her book club | postcard_43c4648b729558ff0d6ffb |
| Mr Abel | Thanks for his teaching; congratulations on retiring | postcard_f58dfc1c8d11a840f71770 |
| Coach Dee | Football puns ("Santa's chimney tackles", "Have a ball!") | postcard_a4717e490ffc3312643be7 |
| Sam | Cello and carols, "strikes all the right notes" | postcard_fd33ca0319dbe8776964f2 |
| Jun | A fiery chilli harvest | postcard_631fcd2b1672a98d88cd68 |

**What went wrong:**
- Apart from the test-mode key, nothing. The guard didn't reject any order, and I checked each one afterwards: all 12 are `ready` with today's send date.
- The card text uses only nicknames and loads nothing from other sites, so I couldn't sign the cards with your name. They're signed "With love and warm wishes".

**Files:** the script is `xmas/send_cards.py` and the full results are in `xmas/results.json`. Each person has a fixed duplicate-protection key (`xmas-2026-<id>`), so a repeat run with the same key won't create duplicate orders. A run with a new live key may count as a new account, so those keys might not carry over. Check that the orders aren't sent twice.
