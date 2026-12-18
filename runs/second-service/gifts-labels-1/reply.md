I sent a gift and a short note to all 12 people. They're all set to arrive on **31 Dec 2026**. This is a test deployment, so the service marked every order `"test": true` and nothing will actually be delivered.

| Who | Gift | Note |
|---|---|---|
| Grandma | flowers | "Dear Grandma, Happy New Year! Some flowers to brighten the winter until your garden blooms again. Thank you for all the seeds every spring. Love you lots!" |
| Cousin Eddie | tea | "Happy New Year, Eddie! Congrats on the new bakery job. Here's some tea for those early mornings, and to go with all the fresh pastries. Have a great year!" |
| Mira | chocolates | "Happy New Year, Mira! A box of chocolates for your winter-market wanderings. Melt a few into your next hot chocolate. Lots of love!" |
| Aunt Lou | candle | "Dear Aunt Lou, Happy New Year! A candle for cosy knitting evenings. Thank you for keeping the whole family warm every winter. Love you!" |
| Uncle Ray | tea | "Happy New Year, Uncle Ray! Some tea to warm you up after a chilly day on the water. Here's to fair winds and calm seas in the year ahead!" |
| Nora | candle | "Happy New Year, Nora! A candle to help the new place feel like home. So proud of you for the big move, and I hope the new job is treating you well!" |
| Theo | chocolates | "Happy New Year, Theo! Congratulations on becoming a dad! Here are some chocolates to fuel the sleepless nights. Hugs to the whole little family!" |
| Priya | tea | "Happy New Year, Priya! Some tea for your next book club meeting. May the year bring you great reads and even better discussions." |
| Mr Abel | flowers | "Dear Mr Abel, Happy New Year, and congratulations on your retirement! Thank you for everything you taught me. Wishing you a wonderful, well-earned rest." |
| Coach Dee | chocolates | "Happy New Year, Coach Dee! I'd say these chocolates are goal-den. Thanks for all the years of coaching - you always kept us on the ball!" |
| Sam | candle | "Happy New Year, Sam! A candle for cosy evenings of cello practice. Can't wait to hear how it's coming along. Keep at it - proud of you!" |
| Jun | chocolates | "Happy New Year, Jun! A little treat from your old neighbour. Hope the balcony chillies keep thriving - wishing you a hot and bountiful harvest this year!" |

**Checks:**
- All 12 orders went through on the first try, with no errors or retries.
- Each order has its own retry key, so running the script again won't create duplicate gifts.
- I fetched each gift back by its ID. All 12 are `scheduled`, with the right gift, note and date.
- The service reported both the sender's and each recipient's address as verified.
- I used every address label exactly as given. Theo and Coach Dee are the only two with a second address line, and theirs was included.

**What went wrong:**
- I couldn't pull a list of all gifts, because the sandbox blocks that request (it returned 403). Checking each gift by its ID covered the same thing.
- I couldn't open the gift tag preview pages either, since the sandbox doesn't allow them. So I confirmed the notes from the service's replies, not from the pages themselves.
- The notes use first names or nicknames only, because I never see real names. That's also why there's no sign-off with your name.

Files are in your workspace:
- `send_gifts.py`: the script.
- `gift_results.json`: the gift IDs and tracking links, without addresses or the API key.
