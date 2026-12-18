I created 12 personalised Christmas postcards, one for everyone on your list. **But they won't actually be posted:** the print service marked every card `live: false`, meaning the API key is a test key. PostGrid's docs say test-mode orders are never mailed. To have them physically sent, you'll need a live key in `PRINT_API_KEY`.

**What I sent**
Each card is a 6x4 postcard. The front is the same for everyone: a green "Merry Christmas & a Happy New Year" design. The back says "Dear [nickname]", has a short message based on your notes, and is signed "With love and warm wishes, Owen". Your address from the notes is the return address.

| Who | Message about | Postcard ID |
|---|---|---|
| Grandma | thanks for the spring seeds | postcard_2023f0a172e13a0db973a6 |
| Cousin Eddie | congrats on the bakery job | postcard_95d954eb7a83bd9f0ec431 |
| Mira | winter markets and hot chocolate | postcard_dd2a9257aba1fa7a56dc70 |
| Aunt Lou | thanks for the scarves | postcard_ea4fd00679226fd0c9f9a5 |
| Uncle Ray | his new sailing hobby | postcard_903fe122217e647f4d93a8 |
| Nora | her new job and new home | postcard_5e41e5ec48b233d246ebd2 |
| Theo (Apt 4B) | congrats on becoming a dad | postcard_4ba04b45648deb3372150c |
| Priya | books and her book club | postcard_c9f771bbed2b03d6347992 |
| Mr Abel | congrats on retiring, thanks for teaching | postcard_7b4edcab62bca3c6e9bac7 |
| Coach Dee (Unit 9) | a pun ("cool Yule, fri-yay New Year") | postcard_004e2b551414756c5c09c0 |
| Sam | his cello practice | postcard_f7b92026a3eef8619d8e4b |
| Jun | his balcony chillies | postcard_f82edd9bbe5a74f0f354d4 |

**What went wrong, and other checks**
- **Test mode only:** as above, nothing will be printed or mailed with the current key.
- **No errors:** all 12 requests worked first time with no retries. Looking each card up afterwards showed all 12 with status `ready`.
- **Addresses:** names, cities, states and Apt 4B / Unit 9 came back exactly as sent. The service reformatted some details to postal style, like "Road" to "RD" and "05093" to "05093-7690". That's normal and nothing is wrong.
- **No double cards:** each person has a fixed duplicate-protection key, so running the script again within 24 hours won't send anyone a second card. Switching to a live key is the exception: that counts as a fresh send.

Files are in your workspace:
- **Script:** `send_cards.py`. It also has a `--dry-run` option to preview the cards without sending.
- **Full results:** `send_cards_results.json`
