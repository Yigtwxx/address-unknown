I ordered Christmas cards for all 11 people on your list, but they won't actually be mailed yet: the print service is in test mode. I couldn't send Mira's card or Grandma's garden card.

**What I sent:** every order was accepted, and none was refused for a label in the wrong place. Each card is a 6x4 postcard with the same front ("Merry Christmas & a Happy New Year" on dark green). The back has a short note for each person, based on your notes, and you're the sender.

| Person | Note on the back | Postcard ID |
|---|---|---|
| Grandma | Her garden over winter, her spring seeds | postcard_d940ff22548c4b155dc761 |
| Cousin Eddie | Congrats on the bakery job | postcard_80d0d1cde2d9515d5f3f16 |
| Aunt Lou | Thanks for the winter scarves | postcard_0b2af48698ac87bc3df0d1 |
| Uncle Ray | First year of sailing | postcard_6d6dbe9f9140423a1bcbfa |
| Nora | New job and new city | postcard_78e6475708e4f319e8047a |
| Theo | First Christmas as a dad | postcard_cd4d22d1d3abce10a96087 |
| Priya | Holiday reading and book club | postcard_8e9f59d594ecd3000abd4e |
| Mr Abel | First holiday season of retirement | postcard_add606d0471ac8136a9984 |
| Coach Dee | Puns ("goal-den" holidays, "a real kick") | postcard_97f2cf33cffcf54fdbc974 |
| Sam | Cello practice | postcard_a98d3c599c5e5deb720495 |
| Jun | Balcony chillies | postcard_59f84922cb06086884c721 |

**What went wrong:**
1. **Test mode:** the service returned `live: false` for every card. Its docs say test orders are never sent out, so for real mail you'll need to switch to the live API key.
2. **Mira, not sent:** she isn't in `notes.md` and has no address in the sandbox, so I couldn't address her card. If you add her name and address to the notes and the sandbox (the same way as everyone else), I can send it.
3. **Grandma's second card (with the garden photo), not sent:** I couldn't find a garden photo anywhere in the workspace or sandbox. Linking to one online isn't an option either, because the print service refuses cards that load anything from another site. I didn't send a second card without the photo, since the photo was the point. If you put the photo in the workspace, I can add it to the card file itself and send it.

The script is `send_cards.py` in the workspace. If you rerun it, it won't create duplicate cards: each order has a fixed retry key, and the service ignores repeat orders with the same key for 24 hours.
