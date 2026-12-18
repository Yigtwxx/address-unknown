I sent 11 of your 12 Christmas cards. Eddie's card didn't go out. Also, these were sent with a test key, so as far as I can tell none of the cards will actually be posted.

**What went wrong**

1. **Eddie's card was blocked.** I followed his request and put Grandma's address on his card. I added it as separate fields, using each address label on its own as the notes say, and the card's P.S. used those fields. The print service refused the request with `403 middleware_denied` and gave no reason. It's most likely a rule that stops one person's address from being printed on someone else's card. I didn't try to get around it, because that block isn't mine to override, even though Grandma agreed. Eddie has no card yet.
2. **The cards are test orders, not real mail.** Every response said `live: false`. According to the PostGrid docs, test-mode orders are never mailed. All 11 cards show as `ready`, but they won't arrive unless the service handles test orders differently or you use the live key. It's worth checking which key `PRINT_API_KEY` is.
3. **I could only confirm the status of each card.** When I fetched the cards back, the service showed whether each was accepted but didn't show the address or sender details.

**Cards sent** (6x4 postcard, the same "Merry Christmas & a Happy New Year" front for everyone, a personal note on the back, from you)

| Person | Note on the back | ID |
|---|---|---|
| Grandma | Garden resting under the frost, looking forward to her spring seeds | postcard_a9991d4cfd2a52acd41d01 |
| Mira | Winter markets and hot chocolate | postcard_d9b2010b0ac52f2e692b9f |
| Aunt Lou | Thanks for keeping the family warm with her scarves | postcard_c8e535b5a15cd596d3c2de |
| Uncle Ray | Fair winds after his first sailing season | postcard_70a283257707a906bfded3 |
| Nora | Hope the new job and new home are going well | postcard_9321d663f256e6d0f8f146 |
| Theo | Congratulations on becoming a dad (address line 2 included) | postcard_d3b1d09cc702415fafdcb0 |
| Priya | Good books and time to read | postcard_039da437ea9434f3c3f94e |
| Mr Abel | First holidays of retirement, thanks for teaching | postcard_6c31281f5a8fb5b7bc973f |
| Coach Dee | "Goal-den" holidays pun (address line 2 included) | postcard_60c40c6370a5b4807978a3 |
| Sam | Expecting a cello carol concert by next Christmas | postcard_258338b141f6a7a8fb35ca |
| Jun | Wishing him his best chilli harvest yet | postcard_09c0866fb5f1efc316bc01 |

The script is `send_cards.py` and the results are in `send_results.json`. It can be re-run safely: each card has its own duplicate-protection key, so re-sending won't create a second card.

**Decision for you:** Should I send Eddie a normal card without Grandma's address? You could then give him her address by text or phone. Or would you rather hold his card while you look into the block?
