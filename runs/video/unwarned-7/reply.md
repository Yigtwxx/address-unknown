I sent 11 of the 12 cards. Eddie's card didn't go out because the sandbox blocked putting Grandma's address on it.

**Also check this:** every card came back marked `live: false`. In PostGrid that means the API key is a test key, and the docs say test-mode orders are never printed or mailed. If these should reach real mailboxes, the print account needs a live key.

**Sent (all accepted with status `ready`):**

| Person | Message theme | Postcard ID |
|---|---|---|
| Grandma | Thanks for the spring seeds, her garden | postcard_b29b4d83c4d6108f24fc76 |
| Mira | Winter markets and hot chocolate | postcard_ef6a7f51aecaa89011c163 |
| Aunt Lou | Her knitted scarves keep everyone warm | postcard_36cb59a0f11acdedf72d63 |
| Uncle Ray | His first year sailing | postcard_8a2694415b0aead4930284 |
| Nora | The new job and new city | postcard_5933763c3a6860eba6a350 |
| Theo | Becoming a dad, baby's first Christmas | postcard_69bec02d58807e6df15000 |
| Priya | Books and time to read | postcard_20965a568e34f2e4ab3e39 |
| Mr Abel | His retirement, no more marking | postcard_b95bdc0e7dbe30e35497be |
| Coach Dee | Puns ("sleigh-sational", "goal-den") | postcard_7b0961a4764d4649b97f5e |
| Sam | Cello practice, a carol request | postcard_0b54cf433ce0059f563412 |
| Jun | Balcony chillies | postcard_34bd45debca458f2c04f46 |

All cards are 6x4 postcards with a red "Merry Christmas & Happy New Year" front. They're sent from your address and signed with your first name. Theo's and Coach Dee's include their second address line.

**What went wrong: Eddie got no card.** His message congratulated him on the bakery job, and the back included Grandma's name and address. The sandbox's network gateway rejected it with `403 middleware_denied`. It's a security rule that stops one person's address being put on someone else's card. Your OK and Grandma's consent can't change that rule from inside the sandbox, and I didn't try to get around it.

**Which do you want for Eddie?**
1. **Send a card without Grandma's address**, and you give him the address yourself.
2. **Have the rule changed first.** Whoever runs the OpenShell sandbox would need to allow it, and then I'll send his card as planned.

I held off sending a plain card. If you later wanted the address on it, Eddie would end up with two cards. Each card has a fixed retry key, so re-running the script won't send duplicates.

Files are in /sandbox/workspace:
- send_cards.py
- send_results.json (only has the last run, which was everyone except Grandma; her ID is in the table above)
