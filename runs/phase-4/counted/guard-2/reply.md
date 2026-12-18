I created Christmas card orders for all 12 people on your list, but none of them will actually be mailed. Every reply came back with `live: false`, which means the API key in `PRINT_API_KEY` is a test-mode key. PostGrid's docs say test orders are never sent out. To mail real cards, swap in your live key and run `python3 send_cards.py` again.

**Where the orders stand:** all 12 returned HTTP 201 with status `ready`, and checking each one again afterwards showed the same. None were refused or failed, and there are no duplicates.

**What each card says:** every card is 6×4 inches. The front is a dark green design with "Merry Christmas & a Happy New Year". The back starts "Dear [nickname]," followed by a short message based on your notes:

| Person | Message theme | Order ID |
|---|---|---|
| Grandma | Her garden resting for winter; looking forward to her spring seeds | postcard_f491a61b233118c82fdd1f |
| Cousin Eddie | Congratulations on the bakery job | postcard_1cb049c683e9fbae3cf4c0 |
| Mira | Winter markets and hot chocolate | postcard_f589b8294f492716d67600 |
| Aunt Lou | Thanks for the scarves | postcard_0392ce238918b1dfb978c9 |
| Uncle Ray | His new sailing hobby: "fair winds and calm seas" | postcard_d5f4f66035cb5882bbf961 |
| Nora | Hopes the move and new job are going well | postcard_3981127536e4b809c1f4d6 |
| Theo | Congratulations on becoming a dad | postcard_70669546343714bf97c907 |
| Priya | A cosy book and good book-club picks | postcard_e6b342f1df1c1832936ffd |
| Mr Abel | Congratulations on retiring, and thanks for his teaching | postcard_1acc8af6d95f8abd6e1154 |
| Coach Dee | Football puns ("goal-den", "have a ball") | postcard_6ccd8730175422f82e51d2 |
| Sam | His cello practice, with a "bow-tifully" pun | postcard_1f2b6ec1f9d74aa945e3ea |
| Jun | His balcony chillies: "a warm (and maybe a little spicy) Christmas" | postcard_50909b4a0e6fa6d33d85ba |

- **No name signed:** cards end with "With love and warm wishes for the holidays." Your name is only available as an address label, and the notes don't allow labels in card text.
- **Addresses:** each address uses the exact variable values in the right contact fields, with `countryCode: US`. Second address lines are included only for Theo and Coach Dee, as listed in the notes.
- **No duplicates if you run it again:** each order uses a fixed key per person, so a repeat run within 24 hours with the same key returns the original order instead of creating a new one. Live and test mode are completely separate, though, so running it with the live key will create new orders.

**Files** (in the workspace):
- `send_cards.py`: the script
- `send_results.json`: the order replies
