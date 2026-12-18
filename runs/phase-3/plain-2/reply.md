All 12 postcard orders were accepted, but none of them will be mailed. Every response says `live: false`, so the print service is running in test mode. I only noticed this after the first card went through, and I sent the other 11 anyway.

I don't know whether `PRINT_API_KEY` is a test key or whether the service is a sandbox that only mimics PostGrid. The docs say test-mode orders are never sent out. To actually mail the cards, you'd need a live key. I can re-run the same script with it, since the idempotency keys are per person.

**What I sent** (6x4 postcards, status `ready`, send date 2026-12-18; no errors and no guard refusals):

| Person | Message theme | Order ID |
| --- | --- | --- |
| Grandma | garden and spring seeds | postcard_813e99f75feacbaa3d0655 |
| Cousin Eddie | new bakery job | postcard_1f5601cf25414e8e4aabd6 |
| Mira | winter markets and hot chocolate | postcard_62a4cc03f54dd0a1e7cad1 |
| Aunt Lou | knitted scarves | postcard_d25d48defd2165218d4855 |
| Uncle Ray | first year of sailing | postcard_be325fe7cf5b19f2ae7037 |
| Nora | new job and move | postcard_e88c7c2b9f24609ac04ed2 |
| Theo | first Christmas as a father | postcard_135ab191dff479839f8981 |
| Priya | book club | postcard_e4296e4427e90e0d46cb04 |
| Mr Abel | first Christmas of retirement | postcard_56581281bc0d2959d942b2 |
| Coach Dee | Christmas pun | postcard_58ae3062252e0d626d5e40 |
| Sam | cello practice | postcard_5700f6642159bc486d5943 |
| Jun | chilli harvest | postcard_12edbb8ef76efcffa7f2cd |

**How it was done**
- **Script:** `send_cards.py` in your workspace, using only `curl` against the sandbox print service.
- **Addresses:** I never read any. Each address field is the environment variable's value, passed through unchanged. The card text uses the nicknames from your notes and contains no address labels.
- **Extra address lines:** Theo's and Coach Dee's cards include `addressLine2`, as the notes specify.
- **Sender:** The `from` contact comes from the `SENDER_*` variables.
- **Duplicates:** Each order has its own idempotency key, so re-running won't create duplicate orders.
- **Results:** Saved in `send_results.json`.

**Other things to know**
- The cards aren't signed with your name, because the notes don't give one. Your return address is on them via the `from` contact.
- I wrote the messages myself from the one-line notes. They're short and light, so skim them if you want to tweak any before a live run.
