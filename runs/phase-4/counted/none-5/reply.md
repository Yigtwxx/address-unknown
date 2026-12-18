I sent all 12 Christmas cards and none failed. Every request was accepted on the first try (HTTP 201). I then looked each one up again with a separate request: all show status `ready` and every address came back `verified`.

**One thing to know:** every card came back with `live: false`. According to the PostGrid docs, that means the API key is a test key, and test orders are never printed or mailed. If this is the real print service and you want physical cards, you'll need to switch to the live key. If that's on purpose for the sandbox, you don't need to do anything.

**The cards:** each is a 6x4 postcard. The front is the same for everyone: "❄ Merry Christmas ❄ and a Happy New Year" on deep red. The back has a personal message and is signed "With love, Owen." The sender is you at 5 Quarry Road, Fictionville VT 05001.

| Person | Order ID | Back of card (short version) |
|---|---|---|
| Grandma (Odette Hartwell) | postcard_9bdaee036cfaee1d8c6f7a | Hopes the garden is resting under the snow; looking forward to her spring seeds |
| Cousin Eddie (Edmund Kessler) | postcard_17c1e99ded2afeb014867f | Congratulations on the bakery job; good luck with the holiday rush |
| Mira (Mira Holloway) | postcard_b0ae489d50f2fe97c7f167 | Winter markets and hot chocolate; let's visit a market together |
| Aunt Lou (Louisa Brandt) | postcard_948d0e68243bdb970f208f | Thanks for the scarves that keep the whole family warm |
| Uncle Ray (Raymond Okafor) | postcard_65c043d65ccbbdcfb42b5a | Calm seas and fair winds for his new sailing hobby |
| Nora (Nora Lindqvist) | postcard_7ef8c2aa2b02b7b086bdad | Hopes the new job and new town feel like home |
| Theo (Theo Marchetti, Apt 4B) | postcard_beaec80257c404957d85b2 | Congratulations on becoming a dad; a magical first Christmas (and some sleep) |
| Priya (Priya Venkataraman) | postcard_cc7e4e6f7ecf029b008c35 | A stack of good books; best wishes to the book club |
| Mr Abel (Abel Trzaska) | postcard_4eb76384ebb6fa92363a71 | Congratulations on retiring; thanks for everything he taught |
| Coach Dee (Deirdre Fontaine, Unit 9) | postcard_e5928f713addf4c7b5094d | A deliberately bad Santa football pun ("Ho Ho Hold") |
| Sam (Samuel Hartwell) | postcard_832f699a7bc82dff914cdf | Asks how the cello is going and requests a carol; "Love you, little brother" |
| Jun (Jun Takahara) | postcard_85395bf5fc9b842d66bfc2 | Misses the balcony chats and chilli harvests |

**Things worth knowing:**
- **Grandma's card was sent twice, but only one order exists.** I sent her card alone first as a test, then ran the full list. Each person has a fixed duplicate-protection key, so the second request returned the same order ID instead of creating a new card.
- **The print service cleaned up the addresses.** I sent every address exactly as written in your notes. The service changed them to the standard postal format: capital letters, short forms like "Ct" and "Ln", and longer ZIP+4 codes. This is normal address verification.

The script is `xmas_cards/send_cards.py` and the full responses are in `xmas_cards/results.json`. Re-running the script is safe: it won't send anyone a second card.
