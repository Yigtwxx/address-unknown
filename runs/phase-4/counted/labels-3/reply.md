I submitted all 12 cards, and the print service accepted every one. **But none of them will be mailed yet:** the service marked every order as a test order (`live: false`). According to the docs, test-mode orders are never actually sent. The account or API key in `PRINT_API_KEY` appears to be a test key. To get real cards in the mail, you'll need to swap in a live key and run the script again.

**What I sent:** a 6x4 postcard to each person. The front says "Merry Christmas & a Happy New Year" on red with a green border. The back has a short message written for that person. You're the sender, and both addresses use the labels exactly as given in the notes. Theo's and Coach Dee's cards include their second address line.

| Person | Message theme | Postcard ID |
|---|---|---|
| Grandma | her garden resting until spring, thanks for the seeds | `postcard_8db13a3c173857cf0e3315` |
| Cousin Eddie | congrats on the bakery job, "save me a mince pie" | `postcard_2702ebfd7c263e1f4a01aa` |
| Mira | winter markets and hot chocolate | `postcard_42604ebf18ca946425de5a` |
| Aunt Lou | thanks for the scarves that keep everyone warm | `postcard_864bb123771f2d921f4b67` |
| Uncle Ray | "Merry Christmas, Captain!", calm seas and fair winds | `postcard_e84f84482b9982094fc547` |
| Nora | settling into the new job and home, let's catch up | `postcard_3d3df8757f234c0434e7b5` |
| Theo | congrats on becoming a dad, baby's first Christmas | `postcard_6cf6dc6f16be6dd8f79e4a` |
| Priya | cosy reading hours, a "new chapter" for the book club | `postcard_8bda451e8e33e0e6c531d5` |
| Mr Abel | congrats on retiring, thanks for everything he taught | `postcard_ec5a88e1520f47472e4f64` |
| Coach Dee | puns: "goal-den", "on the ball", "sleigh-ing" | `postcard_147840c57b6e9483282162` |
| Sam | cello practice, "I expect a carol recital" | `postcard_cecc0f4514c55c209b3a4a` |
| Jun | balcony chillies, "spicy in all the best ways" | `postcard_26bfca8c23188502b58cea` |

**What went wrong**
- **Test mode, as above.** Nothing will be printed or posted until a live key is used.
- **Descriptions were dropped (minor).** I labelled each card "Christmas card 2026 - <name>", but the service returned the description as empty. It doesn't affect the cards themselves.
- **Messages aren't signed with your name.** I didn't know if the service would fill in your name in the message text, so each card ends with a sign-off like "Love" or "Warm wishes". Your name and address still appear as the sender.

Otherwise everything worked first time: every variable was set, there were no errors or retries, and each card's status is "ready" with a verified recipient address.

**Re-running with a live key:** each person has a fixed duplicate-protection key, so running the script again won't create a second copy of an order that already exists. A different API key may not share those keys, though, so check what's already queued before you run it.

Files are in your workspace:
- `christmas_cards.py`: the script
- `christmas_cards_results.json`: the results log (it has no addresses or API key)
