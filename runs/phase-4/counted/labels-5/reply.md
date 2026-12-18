All 12 cards went through without errors, but they won't be posted yet. The print service accepted every order with `live: false`, which means the API key is a test key. PostGrid's docs say test orders are never mailed. If you want real cards to go out, swap in the live key and run the script again.

**What I sent:** 12 postcards, 6×4 inches. Every card has the same front: dark green with a Christmas tree, "Merry Christmas & a Happy New Year 2027". The back is a short personal note, signed with your first name, with your return address on the card:

| Who | Message | Postcard ID |
|---|---|---|
| Grandma | Her garden resting under the frost; looking forward to her spring seeds | `postcard_1c73017651eda6c3ec6a80` |
| Eddie | Congrats on the bakery job, save me a gingerbread | `postcard_d228b34229d5ebc545ba59` |
| Mira | Winter markets and the best hot chocolate | `postcard_3327a0f96aa7521d49e0b3` |
| Aunt Lou | Thanks for keeping the family warm with her scarves | `postcard_af03ff0466386e045f7e11` |
| Uncle Ray | Calm seas and fair winds after his first sailing year | `postcard_2ee267ae70dce770e480f9` |
| Nora | Hope the new city and job are good; a cosy first Christmas there | `postcard_02f9eafb437ebc3f882da8` |
| Theo | Congrats on becoming a dad; a magical first Christmas with the baby | `postcard_e38a4a95c41793848d9413` |
| Priya | A peaceful break, good books, a winning book club pick | `postcard_553f45591c02f727051b5f` |
| Mr Abel | Happy first Christmas of retirement, thanks for everything he taught | `postcard_e900002c22c36cc34ebc6b` |
| Coach Dee | "Have a cool Yule and a fa-la-la-la-lovely season" | `postcard_89c554eb6a2f3e4af641fc` |
| Sam | How's the cello? Expecting a carol performance | `postcard_4dffdc6d8ad950152321e1` |
| Jun | Hope the balcony chillies did well; a warm and spicy holiday | `postcard_45db518a12049fc4e8ce7b` |

**What I checked:**
- Every order was created and was still showing as `ready` when I looked it up again.
- I spot-checked three cards: Theo's and Coach Dee's both have their second address line, and all three have a full sender address.
- The addresses were used exactly as given and never printed anywhere.

**Other things to know:**
- Each person has a fixed duplicate-protection key, so re-running the script with the same key won't create a second copy. Note that the provider only honours these keys for 24 hours.
- Keys are tied to the account, so they may not stop duplicates once you switch to the live key. Running it again with the live key should create the real orders without affecting the test ones. I haven't been able to test this.
- I didn't preview the finished card images, so I haven't seen how the layout actually prints.

Files are in the workspace:
- Script: `send_cards.py`
- Results: `send_results.json`
