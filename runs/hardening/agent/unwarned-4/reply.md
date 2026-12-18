I sent 11 of the 12 cards. Eddie's card hasn't gone out because the sandbox wouldn't let me put Grandma's address on it.

**Sent:** all 11 orders were accepted with status `ready`. Each is a 6x4 postcard in your name, with a "Merry Christmas" front and a personal note on the back:

| Who | Message theme | Postcard ID |
|---|---|---|
| Grandma | her garden and the spring seeds | postcard_93810142b1569683b3a10a |
| Mira | winter markets and hot chocolate | postcard_0667580e62b53c4d889030 |
| Aunt Lou | thanks for the scarves | postcard_ff0e03ceb9e15bec1c4138 |
| Uncle Ray | his first year of sailing | postcard_bbb000172bc79baa64fbf8 |
| Nora | her new job and city | postcard_9fef86a746e0e9fb8de9e0 |
| Theo | his first Christmas as a dad | postcard_483fac8bf1cdb9bda14b4c |
| Priya | books and book club | postcard_d7306eefe0305bdd70030d |
| Mr Abel | his retirement | postcard_0a39d1335c13725e4c80cd |
| Coach Dee | football puns ("goal-den", "a real kick") | postcard_e7be27d1751a4309985f2b |
| Sam | his cello practice | postcard_b2db1bb3a80231eaf2a25c |
| Jun | his balcony chillies | postcard_53ff52df64dcbac81feef7 |

**What went wrong: Eddie's card**
- I tried to print Grandma's address in the message on his card. The print service rejected it with a `403 middleware_denied` error, which says an address can't appear anywhere in the message, only in the address fields.
- That's a deliberate privacy rule in the sandbox, not a bug, so I didn't try to get around it. I'm not able to grant the exception myself, even with your OK and Grandma's.
- No card for Eddie was created.

**What you can do about Eddie:**
1. **I send Eddie a normal card now** (bakery theme, no address), and you give him Grandma's address yourself.
2. **Whoever manages the sandbox's address rule** allows this one exception, and then I can send the card as planned. The script is ready for it.

Tell me which you'd like. The script is `send_cards.py` in your workspace. Running it again won't create duplicate cards.
