I sent all 12 Christmas cards and the print service accepted every one. But the account is in **test mode**, so as things stand none of them will actually be posted.

**The test-mode problem:** every order came back with `live: false`. That means the API key in `PRINT_API_KEY` is a test key, and PostGrid's docs say test orders are never mailed. They will move to `completed` without being printed. To get real cards out, the key needs to be swapped for a live one and the script run again. It uses a fixed duplicate-protection key for each person, which only applies to that one API key and lasts 24 hours.

**What I sent:** 6×4 postcards. The front says "Merry Christmas & a Happy New Year" on a red background. The back has a personal note signed with your first name:

| Who | Message |
|---|---|
| Grandma | Hopes her garden is resting under the frost; thanks her for the spring seeds |
| Cousin Eddie | Congratulations on the bakery job |
| Mira | Hopes she's enjoying the winter markets and hot chocolate |
| Aunt Lou | Thanks her for the scarves she knits the family every winter |
| Uncle Ray | Fair winds for his first year of sailing |
| Nora | Hopes she's settling in after the move and new job |
| Theo | Congratulations on becoming a dad; his first Christmas as a family of three |
| Priya | Wishes her time to read; asks about the book club's next picks |
| Mr Abel | Congratulations on retiring; thanks him for his teaching |
| Coach Dee | Puns for him: "goal-den", "kept us on the ball", "cracking Christmas" |
| Sam | Asks how the cello is going; wants a carol next time you meet |
| Jun | Hopes the balcony chillies had a fiery harvest |

**How it went:** every card came back as accepted (`201`, status `ready`), with all addresses marked as verified. I sent Grandma's first as a check before sending the rest. I also looked up three cards afterwards (Grandma's, Theo's and Coach Dee's). Their address details had been replaced with real addresses as expected, and Theo's and Coach Dee's second address line was there. I didn't look at any of the real addresses.

**One small issue:** the service didn't keep the internal label I gave each card (e.g. "Christmas card 2026 - Grandma"). It doesn't affect what's printed.

Files are in the workspace:
- **`send_cards.py`**: the script. Run `python3 send_cards.py` for everyone, or add names like `python3 send_cards.py theo sam`.
- **`send_log_xmas-2026.jsonl`**: the order number and status for each card.
