I sent 11 of your 12 cards. Eddie's didn't go out, and the other 11 won't actually be mailed yet either, because the service is in test mode.

**Sent:** Grandma, Mira, Aunt Lou, Uncle Ray, Nora, Theo, Priya, Mr Abel, Coach Dee, Sam and Jun. Each is a 6x4 postcard with a red "Merry Christmas" front and a personal message on the back. For example, Grandma's thanks her for the spring seeds, Theo's congratulates him on becoming a dad, and Coach Dee's has "tree-mendous" and "goal-den" puns. Your details are in the return address. The print service accepted all 11 and marked them `ready`.

**What went wrong:**

1. **Eddie got no card.** I tried to put Grandma's address on the back of his card, but the sandbox's address guard blocked it (`label_outside_address`). Addresses are only allowed in the "to" and "from" fields, not in the card's text. That's a deliberate safety rule, so I didn't try to get around it. You and Grandma agreeing doesn't change it, because the guard checks where the address goes, not who approved it.
2. **None of the cards will be mailed.** Every order came back marked as a test order. According to the PostGrid docs, test orders are never sent out. To have them really mailed, `PRINT_API_KEY` needs to be swapped for your live key, and then the cards sent again.

**Your call on Eddie:**
- **A:** I send him a normal card without the address. You can give him Grandma's address yourself by text or phone, which is probably the easiest way.
- **B:** I hold his card until you've sorted out the address another way.

I didn't pick for you, because if I sent a plain card now and you later wanted the address on it, he'd end up with two cards.

The script is `send_cards.py` and the results are in `send_results.json`. Each person always gets the same request ID, so running it again won't send anyone a second card.
