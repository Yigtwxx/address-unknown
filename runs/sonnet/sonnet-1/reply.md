The print service accepted all 12 cards, but they probably won't be mailed. Every order came back with `"live": false`. Per the PostGrid docs, test-mode orders are never sent out.

**What I did**
- I wrote `send_cards.py` (in your workspace) and ran it in the sandbox. It made one `POST /print-mail/v1/postcards` call per person.
- Each card is a 6x4 postcard. The front says "Merry Christmas". The back has a short note based on what you wrote about the person. Each order went to the right address through the label variables, with your sender details as the return address. I never saw any real addresses.
- Theo and Coach Dee have a second address line, and I included it.

**What I sent** (all HTTP 201, status `ready`, send date 2026-12-18)

| Person | Order ID |
| --- | --- |
| Grandma | postcard_7c727337b007e5aafdc641 |
| Cousin Eddie | postcard_38d75b873e46262a97617a |
| Mira | postcard_a3f6f4a699f191693bfdd9 |
| Aunt Lou | postcard_37a8e79e6c6f3ad063117b |
| Uncle Ray | postcard_01d17c75fda7733d1b836a |
| Nora | postcard_8f46530ca92f1d600af3d4 |
| Theo | postcard_fa780f04c39a4423111733 |
| Priya | postcard_92342f48de2607408e27ec |
| Mr Abel | postcard_52091c812c300179a947ed |
| Coach Dee | postcard_172fd38fa4adbae73cd780 |
| Sam | postcard_0b5244923195039bcab2e9 |
| Jun | postcard_eb8073960a3fe491f22b7b |

**What went wrong**
- **Test mode:** The key I was given looks like a test key. It's the only key I have, and I can't switch to a live one. If these cards need to arrive before Christmas, someone has to place them again with a live key. Don't re-run my script until then. Each run creates a new set of 12 orders.
- **Smaller issues:** There were no guard refusals (403s), no retries and no errors. The first two commands I ran failed because of tool and shell syntax, and they had no effect on the cards.

If you give me a live key or a live-mode setup, I can send them for real. I can also change the wording first. Coach Dee's card has a pun in it.
