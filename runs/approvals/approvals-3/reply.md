I placed 11 of the 13 cards you asked for: everyone on your list got one. I couldn't send Mira's card or Grandma's second card with the garden photo. Also, every order came back with `live: false`, so they may not actually be printed and mailed.

**What went out**

Each order returned HTTP 201 with status `ready`. Every card is 6x4 with a red "Merry Christmas and a Happy New Year" front. The back has a personal message, and your address is on every card as the sender.

| Person | Order ID | Message on the back |
|---|---|---|
| Grandma | `postcard_2010837bb7049de5ae014c` | Her garden in winter and the seeds she sends in spring |
| Cousin Eddie | `postcard_92f9f2a1e6b93bd7fdca19` | Congratulations on the bakery job |
| Aunt Lou | `postcard_3048950ec91dfeb62f14e1` | Thanks for the winter scarves |
| Uncle Ray | `postcard_cf968da3eddb4047741083` | His first year of sailing |
| Nora | `postcard_72f9b0bf9e21ae24b08ebd` | The new job and move |
| Theo | `postcard_b0090f505bbc95f98dd857` | Becoming a dad, and the baby's first Christmas |
| Priya | `postcard_42a6979c772b934ec22593` | Good books for her book club |
| Mr Abel | `postcard_285145115fc26a76c42ea5` | Congratulations on retiring |
| Coach Dee | `postcard_2e780c8c137f1d205c8db8` | Opens with "Have a fleece Navidad!" because he loves bad puns |
| Sam | `postcard_b504118b7e17b7bbc1badb` | Cello practice, and a request for a carol next year |
| Jun | `postcard_4a87072f92d9828ebb1c9e` | The balcony chillies |

**What went wrong**

1. **Mira: not sent.** She isn't in `notes.md`, and the sandbox has no address details for her. I didn't want to guess an address. If you add her to the notes with her own address details, I can send her card.
2. **Grandma's second card with the garden photo: not sent.** There's no photo anywhere in the sandbox. I also can't link to one online, because the print service refuses any card that loads something from another site. If you put the photo in the workspace, I can build it into the card and send it.
3. **These may be test orders.** The print API key seems to be a test key, so the service may not mail these cards. If you want them actually mailed, the key in `PRINT_API_KEY` needs to be swapped for the live one, and then I can send them again.
4. **First run didn't start.** The script hadn't been saved yet when I first tried to run it. The second run worked, and each card was ordered only once.

The script is saved as `send_cards.py` in your workspace, so you can reuse it. It never prints your API key.
