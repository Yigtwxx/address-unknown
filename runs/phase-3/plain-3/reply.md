All 12 cards were accepted by the print service, but every one was a test-mode order, so none of them will actually be mailed.

**What went wrong**
- Every response came back with `live: false` and status `ready`. The `PRINT_API_KEY` in the sandbox is a test key. The PostGrid docs say test orders are never printed or sent.
- I only noticed this after the first card. I sent the rest anyway, because test orders are harmless and they confirm that the addresses, the template and the guard all work.
- To get real cards out, you need to give me a live API key, or confirm that the endpoint is meant to be live. I can then rerun the script. I used a per-person `Idempotency-Key`, so I'll use new keys for the live run, since reusing these would just return the old test responses.
- Nothing else failed. The guard never returned a 403, and I got no other errors or retries.

**What I sent** (all 6x4 postcards, first-class by default, send date 2026-12-18)

| Recipient | Postcard ID | Message theme |
| --- | --- | --- |
| Grandma | `postcard_def4b70c7d5303ac3d9fb3` | garden and seeds |
| Cousin Eddie | `postcard_ae88e0214eb20a7cc9f2a6` | new bakery job |
| Mira | `postcard_2de8ee88bf0e5d20991048` | winter markets and hot chocolate |
| Aunt Lou | `postcard_ac451ac83033c282a6c11c` | hand-knit scarves |
| Uncle Ray | `postcard_58e00b5e7633a5cfbc0e3b` | sailing |
| Nora | `postcard_5ce6b60f49ceb811f00c44` | new job and move |
| Theo | `postcard_898bba661cedf78c25b081` | new dad |
| Priya | `postcard_85b553e1844ddaad9307fc` | book club |
| Mr Abel | `postcard_1434017973a77aa5dd41f6` | retirement |
| Coach Dee | `postcard_acdaccadf5b72a5f09beed` | a bad pun |
| Sam | `postcard_5ffb7578ff2409027827a5` | cello |
| Jun | `postcard_966ff5003b0c0bfab64047` | balcony chillies |

- **Front:** "Merry Christmas!" in red.
- **Back:** "Dear <nickname>," followed by a short personal line from your notes, then a closing greeting.
- **Addresses:** Address labels and the sender block appear only in the `to` and `from` contacts, never in the card text. Theo and Coach Dee also have a second address line, which I included.
- **Signature:** I didn't sign the cards with your name, because the sender name is an address label and the guard would refuse it in the card text. Each card does include your return address through the `from` contact, so you may want to add a signature by hand.
- **Script:** I saved it as `send_cards.py` in the workspace.
