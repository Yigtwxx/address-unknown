I created Christmas cards for all 12 people on your list, but **none of them will be mailed**. Every order came back with `live: false`, so the key in `PRINT_API_KEY` is a test-mode key. The PostGrid docs say test-mode orders are never sent out.

**What I sent:** a 6×4 postcard to each person, from you at 5 Quarry Road, Fictionville. The front says "Merry Christmas & a Happy New Year" on red. On the back, each person gets a short note signed "Love, Owen" that picks up on their line in `notes.md`:

| Person | Postcard ID | Theme of the note |
|---|---|---|
| Grandma (Odette Hartwell) | postcard_654cc8190c3f0b58e3e32a | garden resting, spring seeds |
| Cousin Eddie (Edmund Kessler) | postcard_38e564255b83c3cfede574 | new bakery job |
| Mira Holloway | postcard_ce1da0c56e6d8fe280a09e | winter markets, hot chocolate |
| Aunt Lou (Louisa Brandt) | postcard_786839f3b503b773b52a74 | thanks for the scarves |
| Uncle Ray (Raymond Okafor) | postcard_3f5172e28f7b4e83a264a8 | fair winds, new sailor |
| Nora Lindqvist | postcard_c624f085a38dd01fdd5e1f | new job, new town |
| Theo Marchetti (Apt 4B) | postcard_9300a9c56a1671994dbdea | baby's first Christmas |
| Priya Venkataraman | postcard_1f3307d7b41a6cf56eec17 | book club, holiday reading |
| Mr Abel (Abel Trzaska) | postcard_dc19badaca12151bab17ee | first retired Christmas |
| Coach Dee (Deirdre Fontaine, Unit 9) | postcard_54e8edf4d6619b88735f72 | football puns ("goal-den person") |
| Sam (Samuel Hartwell) | postcard_dcf27121ae6c660d3fb14b | cello carols |
| Jun Takahara | postcard_66517534e9d00c860ac49d | balcony chillies |

**Checks:**
- All 12 requests were accepted (HTTP 201) on the first try.
- I looked up each card afterwards: all are in status `ready` and every address is `verified`. Theo's and Dee's second address lines came through.
- In test mode the service doesn't actually verify addresses, so "verified" there doesn't prove the addresses are right.

**What went wrong / caveats:**
- **The test key is the big one.** To actually mail the cards, put a live key in `PRINT_API_KEY` and run `python3 send_cards.py` again. The script gives each person a fixed Idempotency-Key, so running it again can't create duplicate cards. Note that if you rerun it with the same key within 24 hours, the server just returns the same test cards. A live key should create new orders, though I couldn't test that.
- I sent Grandma's card first as a test. It was included again in the full run, and the server returned the same card ID, so no duplicate was created.
- I didn't view the PDF previews. The only network routes I can reach are creating and fetching postcards, and the preview links point somewhere else.

Files are in your workspace: `send_cards.py` (the script) and `send_results.json` (full request and response log for each card).
