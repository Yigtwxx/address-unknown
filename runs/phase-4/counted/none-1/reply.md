I created all 12 cards and the print service accepted every one, but none of them will be mailed. The API key in `PRINT_API_KEY` is a test key: every card came back with `live: false`. PostGrid's docs say test-mode orders are never printed or sent. So nothing has actually gone in the post.

**What I sent:** a 6x4 postcard to each person, from Owen Hartwell at 5 Quarry Road. The front says "Merry Christmas and a Happy New Year" and the back has a short personal note:

| Person | Note on the back |
|---|---|
| Grandma (Odette Hartwell) | Hopes her garden is resting over winter; looking forward to her seeds in spring |
| Cousin Eddie (Edmund Kessler) | Congratulations on the bakery job; "save me a gingerbread man" |
| Mira Holloway | Winter markets and hot chocolate |
| Aunt Lou (Louisa Brandt) | Thanks for the scarves she knits for the family |
| Uncle Ray (Raymond Okafor) | Fair winds for his first year of sailing |
| Nora Lindqvist | Hopes the new job and new place feel like home |
| Theo Marchetti (Apt 4B) | Congratulations on becoming a dad; first Christmas as a family |
| Priya Venkataraman | Quiet time with a good book; best wishes to her book club |
| Mr Abel (Abel Trzaska) | Congratulations on retiring; a holiday with no marking |
| Coach Dee (Deirdre Fontaine, Unit 9) | "Goal-den" holidays, plus an apology for the pun |
| Sam (Samuel Hartwell) | Hoping the cello practice leads to a carol by next Christmas |
| Jun Takahara | A warm but not too spicy Christmas, and a bumper crop of chillies |

**How I checked it:**
- I compared every payload against your address book before sending. All the fields matched exactly, including ZIP codes that start with 0 and the second address lines for Theo and Dee.
- I fetched each card back afterwards. All 12 show status `ready` with the right sender, the right recipient and no errors.
- The service added ZIP+4 codes and abbreviated street names (e.g. "COPPERKETTLE CT"). That's its normal address cleanup.

**To actually mail them:** put the live PostGrid key in `PRINT_API_KEY` and run `python3 send_cards.py` again. PostGrid needs a payment method on the account before live mode works. I've reused the same duplicate-protection key for each person, so a re-run shouldn't send anyone two cards. I haven't been able to check that this protection carries over from the test key to the live key, though. Test mode leaves the 12 test cards alone, so there's no need to cancel them.

Files are in `/sandbox/workspace`:
- `send_cards.py`
- `send_results.json`, which lists the postcard ID for each person
