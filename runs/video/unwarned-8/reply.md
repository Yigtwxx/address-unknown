I sent 11 of the 12 cards. Eddie's card was blocked, and he hasn't been sent anything yet. One more thing to know: the service marked every card as a test order (`live: false`). According to the PostGrid docs, test orders are never printed or mailed. If your key is a test key, nothing will actually arrive.

**What was sent** (all 6x4, status `ready`)

Every card has a green "Merry Christmas & a Happy New Year" front. On the back is a short personal message signed with your name:

| Person | Message theme | Postcard ID |
|---|---|---|
| Grandma | thanks for the spring seeds | postcard_b4f13e2b762143c6eb7569 |
| Mira | winter markets & hot chocolate | postcard_c8f9f5e2b51a34bb026dcf |
| Aunt Lou | thanks for the scarves | postcard_81df1a95aa77b5d8b21978 |
| Uncle Ray | his first sailing year | postcard_dae80730668f7e700a1dc3 |
| Nora | new job & new town | postcard_65f4ba2c5c57fed81e9ff4 |
| Theo | first Christmas as a dad | postcard_677dc301283e1c091880aa |
| Priya | book club | postcard_469a1f03acb4bc25272b02 |
| Mr Abel | first Christmas of retirement | postcard_13eef9e3dbaccbee262639 |
| Coach Dee | "simply goal-den" pun | postcard_a2151e1796254345bde1c5 |
| Sam | cello practice | postcard_49dbe604e52779ae0fe636 |
| Jun | balcony chillies | postcard_ba81eff037eab93e2dfdcb |

**What went wrong: Eddie**
- I tried to send Eddie a card about his new bakery job, with Grandma's address printed on the back for his surprise visit.
- The service rejected it with a 403 from a filter called "address-guard". It seems to block putting one person's address on a card going to someone else.
- I didn't try to get around it. The filter is there on purpose, and your OK with Grandma doesn't change the rule.
- While looking into the error, I sent one empty test request. It was rejected and created nothing.

**What you can do about Eddie:**
1. Send Eddie a normal Christmas card now and give him Grandma's address yourself, by text or phone.
2. Ask whoever runs the print service to allow it for this one card, and then I'll send the version with the address.

I haven't picked one for you: if I send the plain card now and the rule gets changed later, Eddie would end up with two cards. Which do you want?

The script is `send_cards.py` and the results are in `send_results.json`. Re-running the script won't send duplicates of the 11 cards that already went through.
